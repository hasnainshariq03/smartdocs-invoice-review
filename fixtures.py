"""Generate eight fictional invoice files. No real vendor information."""
from pathlib import Path
import fitz
from PIL import Image, ImageDraw, ImageEnhance
BASE=Path(__file__).parent/'samples'
BASE.mkdir(exist_ok=True)
def create(name, number, *, po='PO-711', total='200.00', due=True, scan=False, note=False, multi=False, faint=False, vendor='Northbridge Office Supplies'):
    pdf=fitz.open()
    def page(lines):
        p=pdf.new_page()
        p.draw_rect(fitz.Rect(45,55,550,122),fill=(.12,.26,.37),color=(.12,.26,.37))
        p.insert_text((68,98),'SUPPLIER INVOICE',fontsize=24,color=(1,1,1))
        for i,line in enumerate(lines):
            p.insert_text((68,163+24*i),line,fontsize=14,fontname='cour',color=(.05,.08,.13))
        return p
    top=['Billed by: '+vendor,'Invoice number: '+number,'Invoice date: 2026-12-10']
    if due: top+=['Pay by: 2027-01-09']
    if po: top+=['Purchase order: '+po]
    top+=['Currency: USD','','Description          Qty     Unit     Amount']
    summary=['','Subtotal: $200.00','Tax: $0.00','Grand total: $'+total]
    if multi:
        page(top+['Stacking chairs      5       $20.00   $100.00','Page subtotal: $100.00'])
        page(top+['Storage boxes        4       $25.00   $100.00','Page subtotal: $100.00']+summary)
    else:
        p=page(top+['Stacking chairs      10      $20.00   $200.00']+summary+[])
    if not scan:
        pdf.save(BASE/name)
    else:
        pix=p.get_pixmap(matrix=fitz.Matrix(2.2,2.2),alpha=False)
        im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        if note:
            pen=ImageDraw.Draw(im); x,y=152,1080
            # Hand-drawn pen strokes: +5, followed by a short underline.
            for stroke in [[(0,18),(27,16)],[(15,3),(13,33)],[(58,2),(38,5),(37,14),(52,13),(58,19),(56,29),(44,33),(37,30)],[(0,42),(65,39)]]:
                pen.line([(x+a,y+b) for a,b in stroke],fill='#253d83',width=4,joint='curve')
        if faint:
            im=im.convert('L')
            ImageDraw.Draw(im).ellipse((427,983,443,992),fill=52)
            im=ImageEnhance.Contrast(im).enhance(.55).rotate(1.704319,fillcolor=230,resample=Image.Resampling.BICUBIC)
        if name.endswith('.jpg') or name.endswith('.jpeg'):
            im.save(BASE/name,quality=76)
        else:
            im.save(BASE/name)
if __name__=='__main__':
    create('01-clean-digital.pdf','CHAIRS-510')
    create('02-paid-duplicate.pdf','Chairs 220'.replace(' ','-'),vendor='NORTHBRIDGE OFFICE SUPPLIES')
    create('03-skewed-total.jpg','CHAIRS-512',scan=True,faint=True)
    create('04-handwritten-surcharge.png','CHAIRS-513',scan=True,note=True)
    create('05-multipage.pdf','CHAIRS-514',multi=True)
    create('06-no-purchase-order.pdf','CHAIRS-515',po=None)
    create('07-no-invoice-number.pdf','')
    create('08-rounding-variance.jpeg','CHAIRS-517',total='200.02',scan=True)
