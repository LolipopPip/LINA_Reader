"""Generate the original demonstration book; optional dependency: reportlab."""
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.lib.pagesizes import A5

HOME = Path(__file__).resolve().parents[1] / "examples"
TITLE = "The Glasshouse at Dawn"
CHAPTERS = [
    ("The quiet morning", [
        "At dawn, Mira followed a narrow path into the old garden. The air was tranquil, and the grass shimmered beneath a thin layer of mist. At the far end of the path stood a glasshouse with a weathered wooden door.",
        "Inside, a luminous patch of sunlight fell across a row of small plants. Several leaves were fragile, but their roots were resilient. Mira placed a notebook on the table and began her observations.",
        "She noticed a curious seedling leaning toward the window. Its delicate stem seemed to be searching for the light. She made a deliberate sketch of the plant and wrote a short note beside it.",
        "Outside, the wind stirred the branches. A little bird paused on the roof, then disappeared beyond the garden wall. Mira smiled and returned to her notebook."
    ]),
    ("An unexpected visitor", [
        "A sudden rustle interrupted the stillness. A small brown cat slipped through the open door, examined the pots, and settled beneath the table. Mira offered it a shallow bowl of water.",
        "The cat was cautious at first. It tilted its head at every unfamiliar sound, but gradually its curiosity overcame its hesitation. It approached the window and watched a falling leaf.",
        "Mira decided to observe it without disturbing it. She kept her movements gentle and recorded the details of its behavior. The smallest gesture could reveal a remarkable amount of information.",
        "When a cloud drifted across the sun, the glasshouse grew dim. The cat stretched, gave a quiet yawn, and curled its tail around its paws."
    ]),
    ("The patient experiment", [
        "After breakfast, Mira began a simple experiment. She arranged three pots along the shelf and changed the position of each one. Every plant received the same amount of water, but the intensity of the light was different.",
        "For several days, she recorded the height of each stem. The differences were subtle, so she took measurements with care. She was determined to avoid drawing a conclusion too early.",
        "On the fifth morning, a pattern became apparent. The seedlings nearest the window had grown noticeably taller. One plant in the shade had developed wider leaves.",
        "The experiment was not finished, but Mira already understood something important: patience and precision were more useful than a hurried guess."
    ]),
    ("A small discovery", [
        "Weeks passed, and the garden became a familiar refuge. The cat returned almost every morning. The plants grew steadily, and the once-empty notebook filled with sketches, observations, and questions.",
        "One afternoon, Mira discovered a tiny flower beneath a leaf. Its pale petals were almost transparent in the sunlight. She leaned closer, fascinated by the intricate structure.",
        "She remembered the fragile seedling she had first seen at dawn. Its progress had been gradual, almost imperceptible from one day to the next. Yet the accumulated changes were extraordinary.",
        "Before leaving, Mira added one final sentence to her notebook: pay attention to the small things. Then she closed the glasshouse door and walked home through the quiet garden."
    ]),
]

def make_pdf():
    path = HOME / "The Glasshouse at Dawn.pdf"
    W,H = A5
    c = canvas.Canvas(str(path), pagesize=A5, pageCompression=1, invariant=1)
    c.setTitle(TITLE); c.setAuthor("LINA Reader"); c.setSubject("Original reading demonstration")
    body = ParagraphStyle("body",fontName="Times-Roman",fontSize=12.5,leading=18.5,textColor=HexColor("#292b2e"),alignment=TA_LEFT)
    for page,(heading,paras) in enumerate(CHAPTERS,1):
        c.setFillColor(HexColor("#f6f4ef"));c.rect(0,0,W,H,fill=1,stroke=0)
        c.setFillColor(HexColor("#535958"));c.setFont("Helvetica",8);c.drawString(37,H-35,"THE GLASSHOUSE AT DAWN")
        c.setStrokeColor(HexColor("#bdbbb4"));c.line(37,H-43,W-37,H-43)
        c.setFillColor(HexColor("#25282b"));c.setFont("Times-Bold",23);c.drawString(37,H-80,heading)
        y=H-104
        for para in paras:
            p=Paragraph(escape(para),body); _,h=p.wrap(W-74,H)
            if y-h<46: raise RuntimeError("Example text exceeds page")
            p.drawOn(c,37,y-h);y-=h+14
        c.setFont("Helvetica",8);c.setFillColor(HexColor("#6e716f"));c.drawCentredString(W/2,24,str(page))
        c.showPage()
    c.save()
def make_epub():
    path=HOME/"The Glasshouse at Dawn.epub"
    with ZipFile(path,"w",compression=ZIP_DEFLATED) as z:
        z.writestr("mimetype","application/epub+zip",compress_type=ZIP_STORED)
        z.writestr("META-INF/container.xml",'<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        manifest=''.join(f'<item id="c{i}" href="chapter{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(1,len(CHAPTERS)+1))
        spine=''.join(f'<itemref idref="c{i}"/>' for i in range(1,len(CHAPTERS)+1))
        z.writestr("EPUB/content.opf",f'<?xml version="1.0" encoding="UTF-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:2f067421-cc8c-466b-89c7-ded034db31f1</dc:identifier><dc:title>{TITLE}</dc:title><dc:creator>LINA Reader</dc:creator><dc:language>en</dc:language><meta property="dcterms:modified">2027-01-01T00:00:00Z</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>{manifest}</manifest><spine>{spine}</spine></package>')
        nav=''.join(f'<li><a href="chapter{i}.xhtml">{escape(h)}</a></li>' for i,(h,_) in enumerate(CHAPTERS,1))
        z.writestr("EPUB/nav.xhtml",f'<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en"><head><title>Contents</title></head><body><nav epub:type="toc"><h1>Contents</h1><ol>{nav}</ol></nav></body></html>')
        for i,(heading,paras) in enumerate(CHAPTERS,1):
            text=''.join(f"<p>{escape(p)}</p>" for p in paras)
            z.writestr(f"EPUB/chapter{i}.xhtml",f'<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml" lang="en"><head><title>{escape(heading)}</title></head><body><h1>{escape(heading)}</h1>{text}</body></html>')

if __name__=="__main__":
    HOME.mkdir(parents=True,exist_ok=True)
    make_pdf();make_epub()
    (HOME/"The Glasshouse at Dawn.txt").write_text(TITLE+"\n\n"+"\n\n".join(h+"\n\n"+"\n\n".join(p) for h,p in CHAPTERS)+"\n",encoding="utf-8")
