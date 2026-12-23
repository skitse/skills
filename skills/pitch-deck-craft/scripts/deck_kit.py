"""产品 PPT 助手（python-pptx, Pillow, numpy）。坐标按 1920×1080 写。
用法：from deck_kit import Deck；示例：python3 deck_kit.py 输出目录
颜色一律走主题色，用户可以在 PowerPoint 里整套换色。"""
import copy, io, os, sys
import numpy as np
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
NS = (f'xmlns:a="{A}" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
# 按产品换色：dk1 墨色，dk2 次要文字，accent1 强调，accent2 渐变末端，accent3 分隔线，accent4 退后的文字
THEME = dict(dk1='1B2430', lt1='FFFFFF', dk2='5C6672', lt2='E6E9EC', accent1='1F4E79', accent2='5E93C2',
             accent3='D5DADF', accent4='A5ADB5', accent5='C98A2B', accent6='0E1116', hlink='1F4E79', folHlink='5C6672')
INK, SUB, KEY, PALE, LINE, WHITE = (TC.TEXT_1, TC.TEXT_2, TC.ACCENT_1, TC.ACCENT_4, TC.ACCENT_3, TC.BACKGROUND_1)
E = lambda v: Emu(int(v * 6350))


def soft_light(edge=(228, 233, 236), at=(.6, .4), size=.8, strength=.5, seed=3):
    """淡柔光底图。edge 是边缘颜色，at 是光心；strength 越小越淡。"""
    w, h = 1600, 900
    y, x = np.mgrid[0:h, 0:w]
    d = np.clip(np.hypot((x / w - at[0]) * 1.25, y / h - at[1]) / size, 0, 1)
    d = (d * d * (3 - 2 * d))[..., None]
    base, far = np.array([252, 252, 251.]), np.array(edge, float) * strength + 243 * (1 - strength)
    im = base + (far - base) * d + np.random.default_rng(seed).normal(0, .7, (h, w, 1))  # 噪点防色带
    buf = io.BytesIO()
    Image.fromarray(np.clip(im, 0, 255).astype('uint8')).save(buf, 'JPEG', quality=90)
    buf.seek(0)
    return buf


class Deck:
    def __init__(self, theme=THEME, font='Microsoft YaHei'):
        self.p = Presentation()
        self.p.slide_width, self.p.slide_height = E(1920), E(1080)
        part = next(r.target_part for r in self.p.slide_master.part.rels.values() if r.reltype.endswith('/theme'))
        x = etree.fromstring(part.blob)
        for k, v in theme.items():
            e = x.find(f'.//{{{A}}}clrScheme/{{{A}}}{k}')
            for c in list(e): e.remove(c)
            etree.SubElement(e, f'{{{A}}}srgbClr').set('val', v)
        for m in ('majorFont', 'minorFont'):
            e = x.find(f'.//{{{A}}}{m}')
            for t in ('latin', 'ea'): e.find(f'{{{A}}}{t}').set('typeface', font)
            for f in e.findall(f'{{{A}}}font'):
                if f.get('script') == 'Hans': f.set('typeface', font)
        part._blob = etree.tostring(x, xml_declaration=True, encoding='UTF-8', standalone=True)
        self.lay = self.p.slide_layouts[5]  # 只有标题
        for ph in list(self.lay.placeholders):
            if ph.placeholder_format.idx != 0: ph._element.getparent().remove(ph._element)
        for l in [l for l in self.p.slide_layouts if l is not self.lay]: self.p.slide_layouts.remove(l)

    def slide(self, notes='', bg=None):
        """bg：图片路径或 soft_light() 的结果。备注会随文件发出去，只写能给对方看的话。"""
        s = self.s = self.p.slides.add_slide(self.lay)
        if bg is not None:
            rid = s.part.get_or_add_image_part(bg)[1]
            s._element.cSld.insert(0, etree.fromstring(
                f'<p:bg {NS}><p:bgPr><a:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch>'
                '</a:blipFill><a:effectLst/></p:bgPr></p:bg>'))
        s.notes_slide.notes_text_frame.text = notes
        return s

    @staticmethod
    def _fill(tf, text, px, color, bold, lh, align):
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, line in enumerate(text.split('\n')):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment, p.line_spacing = align, lh
            r = p.add_run()
            r.text, r.font.size, r.font.bold = line, Pt(px / 2), bold
            r.font.color.theme_color = color

    def text(self, text, x, y, px, w=None, color=INK, bold=False, lh=1.0, align=PP_ALIGN.LEFT):
        b = self.s.shapes.add_textbox(E(x), E(y), E(w or 1860 - x), E(px * 1.35 * lh * (text.count('\n') + 1)))
        self._fill(b.text_frame, text, px, color, bold, lh, align)
        return b

    def title(self, text, x=120, y=60, px=76, w=None, lh=.95, align=PP_ALIGN.LEFT):
        """每页必须有且只有一个。放在其他元素之后调用，它就在最上层。"""
        t = self.s.shapes.title
        t.left, t.top, t.width, t.height = E(x), E(y), E(w or 1860 - x), E(px * 1.4 * lh * (text.count('\n') + 1))
        self._fill(t.text_frame, text, px, INK, True, lh, align)
        t.text_frame.vertical_anchor = MSO_ANCHOR.TOP
        self.s.shapes._spTree.append(t._element)
        return t

    def line(self, x1, y1, x2, y2, color=LINE, pt=.75):
        l = self.s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2))
        l.line.color.theme_color, l.line.width = color, Pt(pt)
        l._element.remove(l._element.find(qn('p:style')))
        return l

    @staticmethod
    def gradient(box, run=None, start='tx1', mid='accent1', end='accent2'):
        """文字渐变，仍可编辑。run 指定第几段文字。一页只给一处。"""
        for p in box.text_frame.paragraphs:
            for i, r in enumerate(p.runs):
                if run is not None and i != run: continue
                rp = r._r.get_or_add_rPr()
                for e in rp.findall(qn('a:solidFill')): rp.remove(e)
                rp.insert(0, etree.fromstring(
                    f'<a:gradFill xmlns:a="{A}" rotWithShape="1"><a:gsLst><a:gs pos="0"><a:schemeClr val="{start}"/></a:gs>'
                    f'<a:gs pos="60000"><a:schemeClr val="{mid}"/></a:gs><a:gs pos="100000"><a:schemeClr val="{end}"/></a:gs>'
                    '</a:gsLst><a:lin ang="2700000" scaled="0"/></a:gradFill>'))
        return box

    def spans(self, parts, x, y, px, w=None, bold=True):
        """一行里多种轻重。parts：[(文字, 颜色[, brightness])]"""
        b = self.text('', x, y, px, w)
        p = b.text_frame.paragraphs[0]
        for r in list(p.runs): p._p.remove(r._r)
        for t, c, *br in parts:
            r = p.add_run()
            r.text, r.font.size, r.font.bold = t, Pt(px / 2), bold
            r.font.color.theme_color = c
            if br: r.font.color.brightness = br[0]
        return b

    def number(self, num, unit, x, y, px, unit_px=None, w=500, color=KEY):
        b = self.text(num, x, y, px, w, color, True)
        r = b.text_frame.paragraphs[0].add_run()
        r.text, r.font.size, r.font.bold = ' ' + unit, Pt((unit_px or max(24, px * .3)) / 2), False
        r.font.color.theme_color = SUB
        return b

    def staircase(self, rows, y=180, px=180, step=250, shift=112, note_x=1180, key=None):
        """rows：[(大词, 小标题, 解释)]；key 是唯一用渐变的那行。"""
        for k, (big, head, body) in enumerate(rows):
            b = self.text(big, 114 + k * shift, y + k * step, px, note_x - 150 - k * shift, bold=True)
            if k == key: self.gradient(b)
            self.text(head, note_x, y + k * step + 28, 38, 620, KEY, True)
            self.text(body, note_x, y + k * step + 90, 32, 620, SUB, lh=1.2)
            if k: self.line(120 + k * shift, y + k * step - 8, 1800, y + k * step - 8)

    def word_wall(self, lines, lit, px=50, top=22, step=92, fade_from=3, end=.5):
        """lit 是唯一亮着的词，必须正好出现一次。每行写长一点，让它左右出血。"""
        assert sum(l.count(lit) for l in lines) == 1, '亮着的词要正好出现一次'
        for k, l in enumerate(lines):
            f = -.13 + (end + .13) * min(1, max(0, k - fade_from + 1) / 4)
            parts = [(l, LINE, f)]
            if lit in l:
                a, b = l.split(lit)
                parts = [(a, LINE, f), (lit, KEY), (b, LINE, f)]
            box = self.spans(parts, [-60, 40, -30, 70, -50, 20][k % 6], top + k * step, px, 2600, bold=False)
            for r in box.text_frame.paragraphs[0].runs:
                if r.text == lit: r.font.bold = True

    def data_row(self, items, y, px, color=KEY, label_px=24, x0=120, x1=1800, unit_px=None):
        """一排数字。逐排减小 px、换更浅的 color，就是数据墙。items：[(数字, 单位, 说明)]"""
        w = (x1 - x0) / len(items)
        for k, (v, u, l) in enumerate(items):
            x = x0 + k * w
            self.line(x, y, x + w - 34, y)
            self.number(v, u, x, y + 12, px, unit_px, w - 10, color)
            self.text(l, x, y + 22 + px * 1.3, label_px, w - 20, SUB if color != PALE else PALE)

    def curve(self, values, x, y, w, h, color=KEY, pt=2.5, lo=None, hi=None, points=1500):
        """真实数据画成可编辑的矢量线，颜色跟主题走。返回 (线, 函数)，函数把 (序号, 数值) 换成页面坐标，用来放标注。
        超出 lo–hi 的部分画到框边。每段同时留最大和最小值，尖峰不会丢。"""
        v = np.asarray(values, float)
        assert np.isfinite(v).all() and len(v) > 1, '数据里有空值或只有一个点'
        lo, hi = v.min() if lo is None else lo, v.max() if hi is None else hi
        span = (hi - lo) or 1
        at = lambda i, val: (x + w * i / (len(v) - 1), y + h * (1 - (min(max(val, lo), hi) - lo) / span))
        idx = np.arange(len(v))
        if len(v) > points:
            keep = {0, len(v) - 1}
            for part in np.array_split(idx, points // 2): keep |= {part[v[part].argmin()], part[v[part].argmax()]}
            idx = np.array(sorted(keep))
        pts = [at(i, v[i]) for i in idx]
        fb = self.s.shapes.build_freeform(E(pts[0][0]), E(pts[0][1]))
        fb.add_line_segments([(E(a), E(b)) for a, b in pts[1:]], close=False)
        sh = fb.convert_to_shape()
        sh.fill.background()
        sh.shadow.inherit = False
        sh.line.color.theme_color, sh.line.width = color, Pt(pt)
        return sh, at

    def picture(self, path, x, y, w, alt, radius=32):
        p = self.s.shapes.add_picture(path, E(x), E(y), width=E(w))
        p.name = alt
        p._element.nvPicPr.cNvPr.set('descr', alt)
        if radius:
            p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
            g = p._element.spPr.find(qn('a:prstGeom'))
            av = g.find(qn('a:avLst'))
            if av is None: av = etree.SubElement(g, qn('a:avLst'))
            for c in list(av): av.remove(c)
            etree.SubElement(av, qn('a:gd'), name='adj', fmla=f'val {int(radius * 6350 / min(p.width, p.height) * 1e5)}')
        return p

    def caption(self, text, y=1010):
        """来源、日期、样本、条件。"""
        return self.text(text, 120, y, 24, 1680, SUB)

    def save(self, path): self.p.save(path)


def demo(out):
    os.makedirs(out, exist_ok=True)
    d = Deck()
    d.slide('示例：字墙。', soft_light(at=(.4, .7)))
    d.word_wall(['散步　看书　做饭　喝茶　画画　种花　钓鱼　下棋　写信　听雨　看云　晒太阳　逛公园'] * 3
                + ['拼图　看展　浇花　骑车　夜跑　观鸟　做木工　露营　划船　织毛衣　拍照　遛狗　练字']
                + ['看海　爬山　泡脚　写诗　折纸　剪纸　品酒　烘焙　集邮　收纳　打坐　放风筝　看星星'] * 7, '夜跑')
    d.title('不是每件事，\n都需要陪伴。', 108, 500, 190)
    d.slide('示例：阶梯。', soft_light(at=(.2, .4)))
    d.title('夜里跑步，缺三样东西', px=68)
    d.staircase([('看见', '前面有什么？', '路灯之间，\n有二十米是黑的。'), ('被看见', '车看得到我吗？', '深色衣服，\n等于隐身。'),
                 ('有人知道', '出事了呢？', '手机在腰包里，\n拿出来要停下。')], key=1)
    d.slide('示例：数据墙。数字是虚构的演示数据。', soft_light((220, 230, 238), (.3, .4)))
    d.title('最早，树影也会被当成人', px=64)
    d.text('41', 104, 150, 300, 480, PALE, True)
    d.text('→', 520, 250, 140, 220, PALE)
    d.gradient(d.text('3', 720, 150, 300, 300, KEY, True))
    d.data_row([('9 / 12', '次', '雨天认对'), ('40', '毫秒', '判断一次'), ('6', '种', '试过的办法')], 590, 80, INK)
    d.data_row([('120', '公里', '实际跑过'), ('14', '晚', '录下的数据'), ('3', '人', '参加测试'), ('2', '款', '试过的灯')], 800, 42, PALE, 20)
    d.caption('示例数据，仅演示版式。')
    d.slide('示例：曲线。数据是算出来的演示数据。', soft_light(at=(.6, .6)))
    t = np.linspace(0, 1, 4000)
    v = 90 + 45 * np.sin(t * 3.1) + 6 * np.sin(t * 160) * (t > .4)
    _, at = d.curve(v, 0, 330, 1920, 520)
    px, py = at(1600, v[1600])
    d.line(px, py - 150, px, py - 20, KEY)
    d.text('从这里开始上坡', px + 16, py - 160, 32, bold=True)
    d.title('跑起来，心跳是这样变的', px=68)
    d.caption('示例数据，仅演示版式。')
    d.save(os.path.join(out, 'demo.pptx'))


if __name__ == '__main__':
    demo(sys.argv[1] if len(sys.argv) > 1 else '.')
