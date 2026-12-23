"""把 pptx 导出成 PDF 和缩略图：python3 render.py 文件.pptx 输出目录
Mac 上装了 PowerPoint 就用它（字体和渐变最准），否则用 LibreOffice。只处理副本。需要 pymupdf、Pillow。"""
import os, shutil, subprocess, sys, time, zlib
import pymupdf
from PIL import Image

src, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(out, exist_ok=True)
# 名字带路径校验码，几份同名文件一起导出也不会互相撞上
name = 'render_copy_%08x' % zlib.crc32((src + out).encode())
cp, pdf = f'{out}/{name}.pptx', f'{out}/{name}.pdf'
if os.path.exists(pdf): os.remove(pdf)

if sys.platform == 'darwin' and os.path.exists('/Applications/Microsoft PowerPoint.app'):
    osa = lambda *l: subprocess.run(['osascript', *sum((['-e', x] for x in l), [])], timeout=70, check=True)
    tell = 'tell application "Microsoft PowerPoint"'
    # 上次没关掉的同名副本会让导出卡住，先关它；用户自己的窗口不动
    osa('with timeout of 15 seconds', tell, f'if exists presentation "{name}.pptx" then close presentation "{name}.pptx" saving no', 'end tell', 'end timeout')
    shutil.copy(src, cp)
    export = lambda: osa('with timeout of 60 seconds', tell, f'open POSIX file "{cp}"', 'delay 1', f'set p to presentation "{name}.pptx"',
        f'save p in POSIX file "{pdf}" as save as PDF', 'close p saving no', 'end tell', 'end timeout')
    try: export()
    except subprocess.SubprocessError:
        time.sleep(15)  # PowerPoint 正忙时等一会儿再试一次
        try: export()
        except subprocess.SubprocessError: sys.exit('PowerPoint 没有响应。看看它有没有弹窗，关掉后重跑。')
else:
    shutil.copy(src, cp)
    subprocess.run([shutil.which('soffice') or 'soffice', '--headless', '--convert-to', 'pdf', '--outdir', out, cp], timeout=110, check=True)
if not os.path.exists(pdf): sys.exit('没有导出 PDF')

d = pymupdf.open(pdf)
ims = []
for i, p in enumerate(d, 1):
    k = 1600 / p.rect.width
    x = p.get_pixmap(matrix=pymupdf.Matrix(k, k))
    im = Image.frombytes('RGB', (x.width, x.height), x.samples)
    im.save(f'{out}/{i:02d}.png')
    ims.append(im.resize((500, round(500 * im.height / im.width))))
h, rows = ims[0].height, -(-len(ims) // 4)
S = Image.new('RGB', (4 * 506, rows * (h + 6)), '#888')
for j, m in enumerate(ims): S.paste(m, (j % 4 * 506, j // 4 * (h + 6)))
S.save(f'{out}/overview.png')
print(f'{len(ims)} 页：{pdf}，总览 {out}/overview.png')
