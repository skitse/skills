#!/usr/bin/env python3
"""功能总表的检查工具，只用标准库，不联网。

    ledger.py options                                  让用户勾选的清单（写进 clone/scope.json）
    ledger.py init   clone/ledger.json --product 名字 --site a=https://a.com --site b=https://b.com
    ledger.py check  clone/ledger.json --stage plan    开工前：拆全了没有
    ledger.py freeze clone/ledger.json --approved "用户的原话"   锁定；以后条目不能删、不能改要求
    ledger.py freeze clone/ledger.json --amend "用户说了什么、改了什么"
    ledger.py next   clone/ledger.json                 下一条该做什么
    ledger.py mark   clone/ledger.json F001 built --by 名字
    ledger.py mark   clone/ledger.json F001 pass  --by 另一个名字 --proof proof/F001.png
    ledger.py mark   clone/ledger.json F001 fail  --by 另一个名字 --note 哪里不对
    ledger.py mark   clone/ledger.json F001 skip  --note 原因 --approved "用户的原话"
    ledger.py check  clone/ledger.json --stage done    收工前：做全了没有
    ledger.py report clone/ledger.json

退出码：0 通过，1 没通过，2 用法或文件有错。
它防的是没学透就开工、漏做和提前宣布完成。它数不出"写得够不够深"，所以 plan 通过后会列出
表里哪里薄，交给用户看；也防不住存心造假，证据仍要有人打开看。
"""

import argparse
import datetime
import hashlib
import json
import os
import sys

AREAS = {
    "acquisition": "官网、内容、投放、落地页",
    "onboarding": "注册、登录、首次使用",
    "core": "用户付钱买的那件事",
    "account": "账户、团队、角色和权限",
    "billing": "套餐、付款、续费、取消、退款、发票",
    "fulfillment": "交付或履约：订单、库存、配送、商家结算、用量发放",
    "notifications": "邮件、短信、站内信、推送",
    "retention": "召回、推荐、会员、活动",
    "support": "帮助中心、工单、在线客服、投诉",
    "admin": "内部后台：查用户、改订单、审核、权限和操作记录",
    "trust": "防滥用、风控、内容审核、安全",
    "data": "导入、导出、删除、隐私请求",
    "integrations": "对外 API、第三方集成、webhook",
    "analytics": "埋点、漏斗、经营报表",
    "operations": "部署、监控、告警、备份恢复、事故处理、状态页",
    "legal": "条款、隐私、牌照、税务、无障碍",
}
MODES = {"full": "完完全全克隆", "merge": "合并几家，做自己的", "functions": "只要功能和流程，外观自己定"}
# 给用户勾选的项，四组，每组不超过 4 个，正好能分四个多选问题。
SCOPE = {
    "前端看得见的": {
        "pages": "全部页面和每页的所有区块",
        "visual": "视觉细节：字体、颜色、间距、图标、三种屏宽",
        "motion": "所有动效：入场、滚动、悬停、转场、加载、数字滚动、canvas/WebGL/视频",
        "interactions": "所有功能和交互：表单校验、弹窗、菜单、筛选、搜索、拖拽、快捷键",
    },
    "容易被漏的前端": {
        "states": "空、加载、出错、无权限、到上限这些状态",
        "loggedin": "登录以后的所有页面",
        "i18n": "多语言、深色模式",
        "clients": "App、浏览器插件、小程序、桌面端",
    },
    "后端": {
        "integrations": "连接的所有外部网站和服务：登录、支付、邮件、地图、统计、客服挂件、CDN、子域名",
        "backend": "服务端功能和数据",
        "billing": "付款、续费、取消、退款、发票",
        "notifications": "邮件、短信、站内信、推送",
    },
    "开门做生意": {
        "admin": "内部后台",
        "support": "帮助中心、工单、在线客服",
        "operations": "部署、监控、备份、状态页",
        "seo": "搜索收录、分享卡片、无障碍、加载速度",
    },
}
OPTIONS = {k: v for group in SCOPE.values() for k, v in group.items()}
# pagecheck.py 会数、会比的项，不用另列清单。
COUNTED = {"pages"}
PRIORITY = {"must": 0, "should": 1, "could": 2}
SEEN = {"yes", "partial", "no", "unknown"}
SURFACE = {"read", "blocked", "out"}
DEPTH = {"deep", "ref"}
STATUS = {"todo", "built", "pass", "skip"}
# 锁定后不许改的字段。做的过程中只应该变 status 和它的附属记录。
LOCKED = ("area", "feature", "priority", "ours", "steps")


class LedgerError(Exception):
    pass


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise LedgerError(f"找不到 {path}")
    except json.JSONDecodeError as e:
        raise LedgerError(f"{path} 不是合法的 JSON：{e}")
    if not isinstance(data, dict):
        raise LedgerError("总表最外层必须是对象")
    for key, kind in (("sites", list), ("areas", dict), ("features", list)):
        if not isinstance(data.get(key), kind):
            raise LedgerError(f"缺少 {key}，或类型不对")
    for key in ("sites", "features"):
        ids = []
        for item in data[key]:
            if not isinstance(item, dict) or not filled(item.get("id")):
                raise LedgerError(f"{key} 里每一项都要有 id")
            ids.append(item["id"])
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise LedgerError(f"{key} 的 id 重复：{', '.join(dup)}")
    return data


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def lock_path(path):
    return os.path.splitext(path)[0] + ".lock.json"


def load_lock(path):
    p = lock_path(path)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def definition(feature):
    return {k: feature.get(k) for k in LOCKED}


def today():
    return datetime.date.today().isoformat()


def exists(path, name):
    full = os.path.join(os.path.dirname(os.path.abspath(path)), name)
    return os.path.isfile(full) and os.path.getsize(full) > 0


def read_json(path, name):
    """总表旁边的文件；没有就返回空的。"""
    if not exists(path, name):
        return {}
    with open(os.path.join(os.path.dirname(os.path.abspath(path)), name), encoding="utf-8") as f:
        return json.load(f)


def scope_items(path, key):
    """scope/<项>.jsonl：这一项底下一条条的东西。"""
    name = f"scope/{key}.jsonl"
    if not exists(path, name):
        return []
    with open(os.path.join(os.path.dirname(os.path.abspath(path)), name), encoding="utf-8") as f:
        try:
            rows = [json.loads(line) for line in f if line.strip()]
        except json.JSONDecodeError as e:
            raise LedgerError(f"{name} 有一行不是合法的 JSON：{e}")
    if not all(isinstance(r, dict) for r in rows):
        raise LedgerError(f"{name} 每行都要是一个对象")
    return rows


def picked(path):
    return [k for k in read_json(path, "scope.json").get("picked") or [] if k in OPTIONS]


def scope_problems(path, data, done):
    """用户勾了什么；勾了的每一项有没有列细、做没做完。"""
    scope = read_json(path, "scope.json")
    if not scope:
        return ["还没让用户勾选要复刻什么：问完写进 scope.json（清单见 ledger.py options）"]
    out = []
    if scope.get("mode") not in MODES:
        out.append("scope.json 的 mode 应为 full / merge / functions")
    if not filled(scope.get("answer")):
        out.append("scope.json 没写 answer（用户勾选时的原话）")
    unknown = sorted(set(scope.get("picked") or []) - set(OPTIONS))
    if unknown:
        out.append("scope.json 里有不认识的项：" + "、".join(unknown))
    if scope.get("mode") == "full" and not picked(path):
        out.append("说要完完全全克隆，却一项都没勾")
    for key in picked(path):
        if key in COUNTED:
            if filled(data.get("pages_na")):
                out.append(f"用户勾了 {key}，总表却写了 pages_na")
            continue
        rows = scope_items(path, key)
        if not rows:
            out.append(f"用户勾了 {key}（{OPTIONS[key]}），但 scope/{key}.jsonl 里一条都没列")
        for n, r in enumerate(rows, 1):
            at = f"scope/{key}.jsonl 第 {n} 条"
            if not filled(r.get("what")) or not filled(r.get("where")):
                out.append(f"{at}：要写 what（是什么）和 where（参考站哪里看到的）")
            elif not done:
                continue
            elif r.get("skip"):
                if not filled(r.get("approved")):
                    out.append(f"{at} {r['what']}：跳过了，但没有用户同意的原话")
            elif proof_problem(path, r.get("proof")):
                out.append(f"{at} {r['what']}：{proof_problem(path, r.get('proof'))}")
            elif not filled(r.get("by")) or not filled(r.get("verified_by")) or r["by"] == r["verified_by"]:
                out.append(f"{at} {r['what']}：要记 by 和 verified_by，且不能是同一个")
    return out


def scope_lock(path):
    return {k: [r.get("what") for r in scope_items(path, k)] for k in picked(path)}


def plan_problems(path, data):
    out = []
    sites = [s["id"] for s in data["sites"]]
    if not sites:
        out.append("一个参考站都没有")
    elif not any(s.get("depth") == "deep" for s in data["sites"]):
        out.append("没有一家标 deep：至少要有一家从头到尾学透")
    for s in data["sites"]:
        if s.get("depth") not in DEPTH:
            out.append(f"站点 {s['id']}：depth 应为 deep（学透）或 ref（只看某一点）")
        elif s["depth"] == "ref" and not filled(s.get("focus")):
            out.append(f"站点 {s['id']}：只做参考，但没写 focus（来学哪一点）")
        elif s["depth"] == "deep" and len(s.get("surfaces") or []) < 2 and not filled(s.get("only")):
            out.append(f"站点 {s['id']}：说学透了，却只列了一个入口；真的只有一个就在 only 写明怎么确认的")
        if not exists(path, f"sites/{s['id']}.md"):
            out.append(f"站点 {s['id']}：没有拆解记录 sites/{s['id']}.md")
        surfaces = s.get("surfaces") or []
        if not surfaces:
            out.append(f"站点 {s['id']}：没有列出子域名和入口")
        for x in surfaces:
            where = x.get("url") or "（没写 url）"
            if not filled(x.get("url")):
                out.append(f"站点 {s['id']}：有一个入口没写 url")
            if x.get("status") not in SURFACE:
                out.append(f"站点 {s['id']} {where}：还没看（status 应为 read / blocked / out）")
            elif x["status"] != "read" and not filled(x.get("note")):
                out.append(f"站点 {s['id']} {where}：标了 {x['status']} 但没写原因")

    used = {f.get("area") for f in data["features"]}
    for area, label in AREAS.items():
        entry = data["areas"].get(area) or {}
        if area not in used and not filled(entry.get("na")):
            out.append(f"业务块 {area}（{label}）：没有功能，也没写为什么不需要")
    if "core" not in used:
        out.append("业务块 core 不能空着：用户付钱买的那件事总得有")
    known = set(AREAS) | set(data["areas"])

    for f in data["features"]:
        i = f["id"]
        if f.get("area") not in known:
            out.append(f"{i}：area {f.get('area')!r} 不在业务块清单里")
        if not filled(f.get("feature")):
            out.append(f"{i}：没写功能是什么")
        if f.get("priority") not in PRIORITY:
            out.append(f"{i}：priority 应为 must / should / could")
        seen = f.get("seen") or {}
        for s in sites:
            if seen.get(s) not in SEEN:
                out.append(f"{i}：没写站点 {s} 有没有（yes / partial / no / unknown）")
        if any(v in ("yes", "partial") for v in seen.values()) and not f.get("evidence"):
            out.append(f"{i}：说别家有，但没有证据链接")
        for e in f.get("evidence") or []:
            if not filled(e) or not (e.startswith(("http://", "https://")) or exists(path, e)):
                out.append(f"{i}：证据 {e!r} 既不是网址，也不是存在的文件")
        if not filled(f.get("ours")):
            out.append(f"{i}：没写我们做成什么样")
        if not filled(f.get("why")):
            out.append(f"{i}：没写为什么选这个做法")
        if not [x for x in (f.get("steps") or []) if filled(x)]:
            out.append(f"{i}：没写验收步骤")
        if f.get("status") not in STATUS:
            out.append(f"{i}：status 应为 todo / built / pass / skip")
    if not data["features"]:
        out.append("功能总表是空的")
    return out


def pages_problems(path, data, done):
    """要复刻的页面列全了没有；收工时看 pagecheck.py 的结果。"""
    if filled(data.get("pages_na")):
        return []
    here = os.path.dirname(os.path.abspath(path))
    pages = os.path.join(here, "pages.json")
    if not exists(path, "pages.json"):
        return ["没有 pages.json：列出要照着做的参考页；真的不需要就在总表里写 pages_na 说明原因"]
    sha = lambda name: hashlib.sha1(open(os.path.join(here, name), "rb").read()).hexdigest()
    if not read_json(path, "pages.json").get("pages"):
        return ["pages.json 里一个页面都没有"]
    parts = read_json(path, "parts.json")
    if not parts or not exists(path, "parts.jsonl") or parts.get("pages") != sha("pages.json") or parts.get("parts") != sha("parts.jsonl"):
        return ["前端一共多少项还没数，或数完又改了：运行 pagecheck.py parts pages.json（重数加 --again）"]
    if not done:
        return []
    if not exists(path, "pagecheck.json"):
        return ["前端没验过：运行 pagecheck.py all pages.json"]
    with open(os.path.join(here, "pagecheck.json"), encoding="utf-8") as f:
        r = json.load(f)
    with open(pages, "rb") as f:
        if hashlib.sha1(f.read()).hexdigest() != r.get("pages"):
            return ["pages.json 在前端验过之后又改了，重新跑 pagecheck.py all"]
    out = []
    if r.get("open") or r.get("unfinished"):
        out.append(f"前端还有 {r.get('open')} 处差异，{r.get('unfinished')} 页没查完")
    if min(r.get("widths") or [9999]) > 480:
        out.append("前端没验手机宽度")
    b = read_json(path, "built.json")
    if not b:
        return out + ["只比过样本，没数过成品：运行 pagecheck.py built pages.json"]
    if b.get("parts") != parts["parts"] or not exists(path, "front.jsonl") or b.get("results") != sha("front.jsonl"):
        return out + ["成品前端数过之后清单或记录又改了，重新跑 pagecheck.py built"]
    if b.get("open") or b.get("unfinished"):
        out.append(f"成品前端该做 {b.get('total')} 项，还有 {b.get('open')} 处没对上，{b.get('unfinished')} 页没查完")
    if min(b.get("widths") or [9999]) > 480:
        out.append("成品前端没验手机宽度")
    return out


def thin_spots(path, data):
    """不算错，但用户点头前该知道的薄弱处。"""
    out = []
    fs = data["features"]
    scope = read_json(path, "scope.json")
    if scope:
        out.append(f"用户选的是：{MODES.get(scope.get('mode'))}；勾了 " + ("、".join(
            f"{k} {len(scope_items(path, k))} 条" if k not in COUNTED else k for k in picked(path)) or "（没勾）"))
        left = [OPTIONS[k] for k in OPTIONS if k not in picked(path)]
        if left:
            out.append(f"没勾的 {len(left)} 项：" + "；".join(left))
    na = [f"{k}（{(data['areas'][k] or {}).get('na')}）" for k in AREAS
          if k in data["areas"] and not any(f.get("area") == k for f in fs)]
    if na:
        out.append(f"{len(na)} 个业务块整块不做：" + "；".join(na))
    one = [k for k in AREAS if sum(f.get("area") == k for f in fs) == 1]
    if one:
        out.append("只有一条功能的业务块，可能还没拆开：" + "、".join(one))
    short = [f["id"] for f in fs if len([x for x in f.get("steps") or [] if filled(x)]) < 3]
    if short:
        out.append(f"{len(short)} 条的验收步骤不到三步，可能没写出错的情况：" + "、".join(short[:10]))
    if exists(path, "pages.json"):
        with open(os.path.join(os.path.dirname(os.path.abspath(path)), "pages.json"), encoding="utf-8") as f:
            spec = json.load(f)
        out.append(f"照着做的页面 {len(spec.get('pages') or [])} 个" + "".join(
            f"；不做 {x.get('ref')}（{x.get('why') or '没写原因'}）" for x in spec.get("skip") or []))
        out.append(f"成品前端要做全的一共 {read_json(path, 'parts.json').get('total')} 项，清单在 parts.jsonl")
    elif filled(data.get("pages_na")):
        out.append(f"不照着做任何页面：{data['pages_na']}")
    for s in data["sites"]:
        seen = [(f.get("seen") or {}).get(s["id"]) for f in fs]
        if s.get("depth") == "deep" and "unknown" in seen:
            out.append(f"学透的 {s['id']} 还有 {seen.count('unknown')} 条不知道有没有")
        if not any(v in ("yes", "partial") for v in seen):
            out.append(f"{s['id']} 一条都没用上，可以不看这家")
    return out


def lock_problems(path, data):
    lock = load_lock(path)
    if lock is None:
        return ["总表还没锁定：先过 plan 检查，用户确认后运行 freeze"]
    out = []
    now = {f["id"]: f for f in data["features"]}
    for i, old in lock["features"].items():
        if i not in now:
            out.append(f"{i}：锁定后被删掉了")
            continue
        changed = [k for k in LOCKED if definition(now[i])[k] != old.get(k)]
        if changed:
            out.append(f"{i}：锁定后改了要求（{', '.join(changed)}）")
    have = scope_lock(path)
    for key, whats in (lock.get("scope") or {}).items():
        if key not in have:
            out.append(f"勾选项 {key}：锁定后被去掉了")
            continue
        gone = [w for w in whats if w not in have[key]]
        if gone:
            out.append(f"scope/{key}.jsonl：锁定后少了 {len(gone)} 条（{'、'.join(map(str, gone[:5]))}）")
    for i in now:
        if i not in lock["features"]:
            out.append(f"{i}：锁定后新加的，要用 freeze --amend 记一笔")
    return out


def feature_done_problem(path, f):
    """一条功能还差什么；没有就返回 None。"""
    status = f.get("status")
    if status == "skip":
        if not filled(f.get("approved")):
            return "跳过了，但没有用户同意的原话"
        return None if filled(f.get("note")) else "跳过了，但没写原因"
    if status == "built":
        return "写完了，还没验收"
    if status != "pass":
        return "没做"
    if not filled(f.get("built_by")) or not filled(f.get("verified_by")):
        return "通过了，但没记是谁做的、谁验的"
    if f["built_by"] == f["verified_by"]:
        return "做的人和验的人是同一个"
    return proof_problem(path, f.get("proof"))


def proof_problem(path, proof):
    if not filled(proof):
        return "没有证据文件"
    full = os.path.join(os.path.dirname(os.path.abspath(path)), proof)
    if not os.path.isfile(full) or os.path.getsize(full) == 0:
        return f"证据文件不存在或是空的：{proof}"
    return None


def done_problems(path, data):
    out = lock_problems(path, data)
    for f in data["features"]:
        p = feature_done_problem(path, f)
        if p:
            out.append(f"{f['id']}（{f.get('priority')}）{f.get('feature')}：{p}")
    return out


def cmd_init(a):
    if os.path.exists(a.ledger):
        raise LedgerError(f"{a.ledger} 已经存在，不覆盖")
    sites = []
    for s in a.site:
        sid, sep, url = s.partition("=")
        if not sep or not sid or not url:
            raise LedgerError(f"--site 要写成 id=网址：{s}")
        # 第一家默认学透，其余默认只看一点
        sites.append({"id": sid, "url": url, "depth": "ref" if sites else "deep", "focus": "",
                      "surfaces": [{"url": url, "status": "", "note": ""}]})
    data = {
        "product": a.product,
        "sites": sites,
        "areas": {k: {"label": v, "na": ""} for k, v in AREAS.items()},
        "features": [],
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.ledger)), exist_ok=True)
    save(a.ledger, data)
    print(f"已建 {a.ledger}：{len(sites)} 个站，{len(AREAS)} 个业务块")
    return 0


def cmd_options(a):
    print("模式（单选）：" + "；".join(f"{k}={v}" for k, v in MODES.items()))
    for group, items in SCOPE.items():
        print(f"\n{group}（多选）")
        for k, v in items.items():
            print(f"  {k}：{v}")
    return 0


def cmd_check(a):
    data = load(a.ledger)
    problems = (plan_problems(a.ledger, data) + pages_problems(a.ledger, data, a.stage == "done")
                + scope_problems(a.ledger, data, a.stage == "done"))
    if a.stage == "done":
        problems += done_problems(a.ledger, data)
    for p in problems:
        print("✗", p)
    print(f"{'没通过，' + str(len(problems)) + ' 处' if problems else '通过'}"
          f"（{a.stage}，{len(data['features'])} 条功能）")
    if a.stage == "plan" and not problems:
        for t in thin_spots(a.ledger, data):
            print("留意：", t)
    return 1 if problems else 0


def cmd_freeze(a):
    data = load(a.ledger)
    problems = (plan_problems(a.ledger, data) + pages_problems(a.ledger, data, False)
                + scope_problems(a.ledger, data, False))
    if problems:
        raise LedgerError(f"plan 检查还有 {len(problems)} 处没过，不能锁定")
    old = load_lock(a.ledger)
    if old and not filled(a.amend):
        raise LedgerError("已经锁定过；要改就用 --amend 写明用户同意了什么")
    if not old and not filled(a.approved):
        raise LedgerError("第一次锁定要用 --approved 写上用户看过总表后的原话")
    history = old["history"] if old else []
    entry = {"date": today(), "note": a.amend or f"首次锁定；用户原话：{a.approved}", "count": len(data["features"])}
    if not old:
        entry["thin"] = thin_spots(a.ledger, data)
    if old:
        now = {f["id"]: f for f in data["features"]}
        entry["removed"] = sorted(set(old["features"]) - set(now))
        entry["added"] = sorted(set(now) - set(old["features"]))
        entry["changed"] = sorted(i for i in now if i in old["features"]
                                  and definition(now[i]) != old["features"][i])
        # 要求变了，旧的验收就不算数
        for i in entry["changed"]:
            if now[i]["status"] == "pass":
                now[i]["status"] = "built"
        save(a.ledger, data)
    history.append(entry)
    save(lock_path(a.ledger), {
        "history": history,
        "features": {f["id"]: definition(f) for f in data["features"]},
        "scope": scope_lock(a.ledger),
    })
    print(f"已锁定 {len(data['features'])} 条")
    return 0


def cmd_mark(a):
    data = load(a.ledger)
    f = next((x for x in data["features"] if x["id"] == a.id), None)
    if f is None:
        raise LedgerError(f"没有 {a.id}")
    if load_lock(a.ledger) is None:
        raise LedgerError("总表还没锁定，先 freeze")
    if a.status == "skip":
        if not filled(a.note) or not filled(a.approved):
            raise LedgerError("skip 要写 --note 原因 和 --approved 用户的原话")
        f.update(status="skip", note=a.note, approved=a.approved)
    else:
        if not filled(a.by):
            raise LedgerError("要写 --by 是谁")
        if a.status == "built":
            f.update(status="built", built_by=a.by)
            for k in ("verified_by", "proof", "approved"):
                f.pop(k, None)
        else:
            if f.get("status") not in ("built", "pass"):
                raise LedgerError(f"{a.id} 还没标 built，不能验收")
            if a.by == f.get("built_by"):
                raise LedgerError("做的人不能验自己的")
            if a.status == "pass":
                bad = proof_problem(a.ledger, a.proof)
                if bad:
                    raise LedgerError(bad)
                f.update(status="pass", verified_by=a.by, proof=a.proof)
            else:
                if not filled(a.note):
                    raise LedgerError("fail 要写 --note 哪里不对")
                f.update(status="todo")
                f.pop("proof", None)
        if filled(a.note):
            f["note"] = a.note
    save(a.ledger, data)
    print(f"{a.id} → {f['status']}")
    return 0


def cmd_next(a):
    data = load(a.ledger)
    todo = [f for f in data["features"] if f.get("status") == "todo"]
    if not todo:
        built = sum(f.get("status") == "built" for f in data["features"])
        print(f"没有待做的；还有 {built} 条等验收" if built else "没有待做的")
        return 0
    f = min(todo, key=lambda x: PRIORITY.get(x.get("priority"), 9))
    print(json.dumps(f, ensure_ascii=False, indent=2))
    return 0


def cmd_report(a):
    data = load(a.ledger)
    fs = data["features"]
    ok = [f for f in fs if f.get("status") == "pass" and not feature_done_problem(a.ledger, f)]
    print(f"# {data.get('product') or '未命名'}：{len(ok)}/{len(fs)} 条验收通过\n")
    print("| 业务块 | 通过 | 等验收 | 没做 | 跳过 |\n|---|---|---|---|---|")
    for area in list(AREAS) + sorted(set(data["areas"]) - set(AREAS)):
        rows = [f for f in fs if f.get("area") == area]
        if not rows:
            print(f"| {area} | 不需要：{(data['areas'].get(area) or {}).get('na') or '没写原因'} | | | |")
            continue
        n = lambda s: sum(f.get("status") == s for f in rows)
        print(f"| {area} | {sum(f in ok for f in rows)} | {n('built')} | {n('todo')} | {n('skip')} |")
    scope = read_json(a.ledger, "scope.json")
    if scope:
        print(f"\n用户选的是：{MODES.get(scope.get('mode'))}")
        for k, label in OPTIONS.items():
            rows = scope_items(a.ledger, k)
            state = "没勾" if k not in picked(a.ledger) else "见前端对数" if k in COUNTED else \
                f"{sum(bool(r.get('verified_by')) for r in rows)}/{len(rows)} 条验过"
            print(f"- {label}：{state}")
    if filled(data.get("pages_na")):
        print(f"\n没有照着做的页面：{data['pages_na']}")
    elif exists(a.ledger, "pagecheck.json"):
        with open(os.path.join(os.path.dirname(os.path.abspath(a.ledger)), "pagecheck.json"), encoding="utf-8") as f:
            r = json.load(f)
        print(f"\n前端复刻：{r['count']} 页，{r['open']} 处差异没解决，认可的差异 {len(r['accepted'])} 处")
        for i, why in r["accepted"].items():
            print(f"- {i}：{why}")
        b = read_json(a.ledger, "built.json")
        if b:
            print(f"\n成品前端：该做 {b['total']} 项，用户同意跳过 {len(b['skipped'])} 项，没对上 {b['open']} 处")
            for x in b["skipped"] + b["told"] + [f"{i}：{why}" for i, why in b["accepted"].items()]:
                print(f"- {x}")
        else:
            print("\n成品前端还没数过")
    skipped = [f for f in fs if f.get("status") == "skip"]
    if skipped:
        print("\n跳过的（算在总数里，不算通过）：")
        for f in skipped:
            print(f"- {f['id']} {f.get('feature')}：{f.get('note')}；用户原话：{f.get('approved') or '没有'}")
    unknown = [(f["id"], s) for f in fs for s, v in (f.get("seen") or {}).items() if v == "unknown"]
    if unknown:
        print(f"\n没查清别家有没有的：{len(unknown)} 处（" +
              "、".join(f"{i}@{s}" for i, s in unknown[:10]) + ("…" if len(unknown) > 10 else "") + "）")
    unread = [(s["id"], x) for s in data["sites"] for x in s.get("surfaces") or [] if x.get("status") != "read"]
    if unread:
        print("\n没看的入口：")
        for sid, x in unread:
            print(f"- {sid} {x.get('url')}：{x.get('note') or '没写原因'}")
    lock = load_lock(a.ledger)
    if lock:
        print(f"\n{lock['history'][0]['date']} {lock['history'][0]['note']}")
    if lock and len(lock["history"]) > 1:
        print("\n锁定后改过：")
        for h in lock["history"][1:]:
            print(f"- {h['date']} {h['note']}（加 {len(h['added'])}，删 {len(h['removed'])}，改 {len(h['changed'])}）")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="功能总表：拆全、锁定、验收")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn):
        s = sub.add_parser(name)
        s.add_argument("ledger")
        s.set_defaults(fn=fn)
        return s

    sub.add_parser("options").set_defaults(fn=cmd_options)
    s = add("init", cmd_init)
    s.add_argument("--product", default="")
    s.add_argument("--site", action="append", default=[])
    s = add("check", cmd_check)
    s.add_argument("--stage", choices=("plan", "done"), required=True)
    s = add("freeze", cmd_freeze)
    s.add_argument("--amend", default="")
    s.add_argument("--approved", default="")
    s = add("mark", cmd_mark)
    s.add_argument("id")
    s.add_argument("status", choices=("built", "pass", "fail", "skip"))
    for o in ("--by", "--proof", "--note", "--approved"):
        s.add_argument(o, default="")
    add("next", cmd_next)
    add("report", cmd_report)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except LedgerError as e:
        print("错误：", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
