"""Create the VM pilot deck with native editable tables and chart data.

Direct OOXML fallback: the presentation runtime is unavailable on this host.
No third-party PowerPoint library or application automation is used.
"""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
import io
import json
import xml.etree.ElementTree as ET
from vm_slide_content import slides
ROOT = Path(__file__).resolve().parents[1]
out = ROOT/'presentation/output'
build = ROOT/'presentation/.build'
out.mkdir(parents=True,exist_ok=True)
build.mkdir(parents=True,exist_ok=True)
NS='xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
def txt(s,size=2200,color='24374B',bold=False):return f'<a:p><a:pPr marL="0" indent="0"><a:spcAft><a:spcPts val="900"/></a:spcAft></a:pPr><a:r><a:rPr lang="en-US" sz="{size}" b="{int(bold)}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>{escape(s)}</a:t></a:r><a:endParaRPr lang="en-US"/></a:p>'
def shape(i,x,y,w,h,lines,size=2200,color='24374B',bold=False):return f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Text {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>'+''.join(txt(s,size,color,bold) for s in lines)+'</p:txBody></p:sp>'
def table(rows,y):
 widths=[int(11000000/len(rows[0]))]*len(rows[0]);height=420000 if len(rows)>5 else 530000
 cells=''
 for j,row in enumerate(rows):
  cells+='<a:tr h="%d">'%height
  for s in row:cells+='<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>'+txt(s,1900,'FFFFFF' if j==0 else '24374B',j==0)+'</a:txBody><a:tcPr marL="120000" marR="90000" marT="60000" marB="20000"><a:solidFill><a:srgbClr val="'+('17344D' if j==0 else ('EDF5F5' if j%2 else 'F5F7FA'))+'"/></a:solidFill></a:tcPr></a:tc>'
  cells+='</a:tr>'
 return '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="8" name="Results table"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="600000" y="%d"/><a:ext cx="11000000" cy="%d"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1"/><a:tblGrid>'%(y,height*len(rows))+''.join('<a:gridCol w="%d"/>'%w for w in widths)+'</a:tblGrid>'+cells+'</a:tbl></a:graphicData></a:graphic></p:graphicFrame>'
group='<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
def rel(items):return '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{t}" Target="{v}"/>' for i,t,v in items)+'</Relationships>'
files={}
files['_rels/.rels']=rel([(1,'officeDocument','ppt/presentation.xml')])
files['ppt/presentation.xml']=f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId99"/></p:sldMasterIdLst><p:sldIdLst>'+''.join(f'<p:sldId id="{256+i}" r:id="rId{i}"/>' for i in range(1,len(slides)+1))+'</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
files['ppt/_rels/presentation.xml.rels']=rel([(i,'slide',f'slides/slide{i}.xml') for i in range(1,len(slides)+1)]+[(99,'slideMaster','slideMasters/slideMaster1.xml'),(100,'notesMaster','notesMasters/notesMaster1.xml')])
files['ppt/slideMasters/slideMaster1.xml']=f'<p:sldMaster {NS}><p:cSld><p:spTree>{group}</p:spTree></p:cSld><p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'
files['ppt/slideMasters/_rels/slideMaster1.xml.rels']=rel([(1,'slideLayout','../slideLayouts/slideLayout1.xml'),(2,'theme','../theme/theme1.xml')])
files['ppt/slideLayouts/slideLayout1.xml']=f'<p:sldLayout {NS} type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>{group}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
files['ppt/slideLayouts/_rels/slideLayout1.xml.rels']=rel([(1,'slideMaster','../slideMasters/slideMaster1.xml')])
files['ppt/theme/theme1.xml']='''<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Research"><a:themeElements><a:clrScheme name="Research"><a:dk1><a:srgbClr val="17344D"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="24374B"/></a:dk2><a:lt2><a:srgbClr val="EDF5F5"/></a:lt2><a:accent1><a:srgbClr val="187D83"/></a:accent1><a:accent2><a:srgbClr val="B8631F"/></a:accent2><a:accent3><a:srgbClr val="687B8E"/></a:accent3><a:accent4><a:srgbClr val="7396B1"/></a:accent4><a:accent5><a:srgbClr val="CCE0E0"/></a:accent5><a:accent6><a:srgbClr val="D5A373"/></a:accent6><a:hlink><a:srgbClr val="187D83"/></a:hlink><a:folHlink><a:srgbClr val="687B8E"/></a:folHlink></a:clrScheme><a:fontScheme name="Arial"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Research"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln><a:ln w="28575"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'''
clrmap='<p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/>'
files['ppt/notesMasters/notesMaster1.xml']=f'<p:notesMaster {NS}><p:cSld><p:spTree>{group}</p:spTree></p:cSld>{clrmap}</p:notesMaster>'
files['ppt/notesMasters/_rels/notesMaster1.xml.rels']=rel([(1,'theme','../theme/theme1.xml')])
# Add the notes master declaration before the slide IDs.
files['ppt/presentation.xml']=files['ppt/presentation.xml'].replace('<p:sldIdLst>','<p:notesMasterIdLst><p:notesMasterId r:id="rId100"/></p:notesMasterIdLst><p:sldIdLst>')

report=json.loads((ROOT/'experiments/results/vm-evaluation-001/summary.json').read_text())
conditions=[r for r in report['results'] if r['status']=='evaluated']
chart_rows=[['Adaptation (%)','Baseline','Enhanced']]+[[int(r['fraction']*100),r['models']['baseline']['f1'],r['models']['enhanced']['f1']] for r in conditions]
# Embed a simple, editable source workbook for the native chart.
workbook={
 '[Content_Types].xml':'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
 '_rels/.rels':rel([(1,'officeDocument','xl/workbook.xml')]),
 'xl/workbook.xml':'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Results" sheetId="1" r:id="rId1"/></sheets></workbook>',
 'xl/_rels/workbook.xml.rels':rel([(1,'worksheet','worksheets/sheet1.xml')])}
sheet='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
for i,row in enumerate(chart_rows,1):
 sheet+=f'<row r="{i}">'
 for j,value in enumerate(row):
  ref=f'{chr(65+j)}{i}'
  sheet+=(f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>' if isinstance(value,str) else f'<c r="{ref}"><v>{value}</v></c>')
 sheet+='</row>'
workbook['xl/worksheets/sheet1.xml']=sheet+'</sheetData></worksheet>'
wb=io.BytesIO()
with ZipFile(wb,'w',ZIP_DEFLATED) as z:
 for name,value in workbook.items():z.writestr(name,value)
binary={'ppt/embeddings/chart-data.xlsx':wb.getvalue()}

def chart_text(label):
 return '<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1800"><a:latin typeface="Arial"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
def axis_title(label):
 return '<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/>'+txt(label,1800)+'</c:rich></c:tx><c:overlay val="0"/></c:title>'
def numref(column,values):
 return f'<c:numRef><c:f>Results!${column}$2:${column}$5</c:f><c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="4"/>'+''.join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i,v in enumerate(values))+'</c:numCache></c:numRef>'
chart='<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><c:lang val="en-US"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/><c:scatterChart><c:scatterStyle val="lineMarker"/><c:varyColors val="0"/>'
for index,(name,color,column) in enumerate([('Baseline','B8631F','B'),('Enhanced','187D83','C')]):
 chart+=f'<c:ser><c:idx val="{index}"/><c:order val="{index}"/><c:tx><c:strRef><c:f>Results!${column}$1</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0"><c:v>{name}</c:v></c:pt></c:strCache></c:strRef></c:tx><c:spPr><a:ln w="32000"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:ln></c:spPr><c:marker><c:symbol val="'+('circle' if index==0 else 'square')+f'"/><c:size val="7"/><c:spPr><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></c:spPr></c:marker><c:xVal>'+numref('A',[r[0] for r in chart_rows[1:]])+'</c:xVal><c:yVal>'+numref(column,[r[index+1] for r in chart_rows[1:]])+'</c:yVal><c:smooth val="0"/></c:ser>'
chart+='<c:axId val="101"/><c:axId val="102"/></c:scatterChart>'
for axis,pos,cross,title,maximum,unit,fmt in [(101,'b',102,'Adaptation pool used (%)',25,5,'0'),(102,'l',101,'F1 score',1,.2,'0.0')]:
 chart+=f'<c:valAx><c:axId val="{axis}"/><c:scaling><c:orientation val="minMax"/><c:max val="{maximum}"/><c:min val="0"/></c:scaling><c:delete val="0"/><c:axPos val="{pos}"/><c:majorGridlines><c:spPr><a:ln><a:solidFill><a:srgbClr val="DDE4EA"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>'+axis_title(title)+f'<c:numFmt formatCode="{fmt}" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'+chart_text(title)+f'<c:crossAx val="{cross}"/><c:crosses val="autoZero"/><c:crossBetween val="midCat"/><c:majorUnit val="{unit}"/></c:valAx>'
chart+='</c:plotArea><c:legend><c:legendPos val="b"/><c:layout/><c:overlay val="0"/>'+chart_text('legend')+'</c:legend><c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'+chart_text('chart')+'<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'
files['ppt/charts/chart1.xml']=chart
files['ppt/charts/_rels/chart1.xml.rels']=rel([(1,'package','../embeddings/chart-data.xlsx')])
chart_frame='<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="9" name="F1 by adaptation"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="600000" y="2100000"/><a:ext cx="11000000" cy="3500000"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="rId3"/></a:graphicData></a:graphic></p:graphicFrame>'
for n,(title,subtitle,body,rows,notes) in enumerate(slides,1):
 if n==1:
  content=shape(2,600000,700000,11000000,2100000,[title],4200,'17344D',True)+shape(3,600000,3200000,11000000,700000,[subtitle],2800,'187D83')+shape(4,600000,4500000,11000000,1200000,body,2400)
 else:
  content=shape(2,600000,380000,11000000,900000,[title],3200,'17344D',True)+shape(3,600000,1330000,11000000,650000,[subtitle],2100,'187D83')
  if rows:
   table_y=2200000 if not body else 3000000
   if body:content+=shape(4,600000,2050000,11000000,800000,body,2200)
   content+=table(rows,table_y)
  elif n==9:
   content+=chart_frame+shape(4,600000,5900000,11000000,450000,['1% skipped: zero rows. Lines connect tested conditions only.'],1600,'687B8E')
  else:content+=shape(4,600000,2200000,11000000,3900000,body,2400)
 content+=shape(5,600000,6500000,11000000,220000,[f'COMP 631     Preliminary VM pilot     21 October 2026                                             {n}'],1000,'687B8E')
 files[f'ppt/slides/slide{n}.xml']=f'<p:sld {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>{group}{content}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
 links=[(1,'slideLayout','../slideLayouts/slideLayout1.xml'),(2,'notesSlide',f'../notesSlides/notesSlide{n}.xml')]
 if n==9:links.append((3,'chart','../charts/chart1.xml'))
 files[f'ppt/slides/_rels/slide{n}.xml.rels']=rel(links)
 note=shape(2,500000,500000,5700000,8000000,[notes],1400).replace('<p:nvPr/>','<p:nvPr><p:ph type="body" idx="1"/></p:nvPr>')
 files[f'ppt/notesSlides/notesSlide{n}.xml']=f'<p:notes {NS}><p:cSld><p:spTree>{group}{note}</p:spTree></p:cSld></p:notes>'
 files[f'ppt/notesSlides/_rels/notesSlide{n}.xml.rels']=rel([(1,'slide',f'../slides/slide{n}.xml'),(2,'notesMaster','../notesMasters/notesMaster1.xml')])
types={'presentation':'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml','slide':'application/vnd.openxmlformats-officedocument.presentationml.slide+xml','slideMaster':'application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml','slideLayout':'application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml','notesSlide':'application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml','notesMaster':'application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml','theme':'application/vnd.openxmlformats-officedocument.theme+xml','chart':'application/vnd.openxmlformats-officedocument.drawingml.chart+xml'}
ct='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/>'
for p in files:
 if p.endswith('.xml'):
  typ='presentation' if p=='ppt/presentation.xml' else 'notesMaster' if '/notesMasters/' in p else 'notesSlide' if '/notesSlides/' in p else 'slideMaster' if '/slideMasters/' in p else 'slideLayout' if '/slideLayouts/' in p else 'theme' if '/theme/' in p else 'chart' if '/charts/' in p else 'slide'
  ct+=f'<Override PartName="/{p}" ContentType="{types[typ]}"/>'
files['[Content_Types].xml']=ct+'</Types>'
for p,s in files.items():ET.fromstring(s)
path=build/'vm-results-draft.pptx'
with ZipFile(path,'w',ZIP_DEFLATED) as z:
 for p,s in files.items():z.writestr(p,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+s)
 for p,data in binary.items():z.writestr(p,data)
(out/'vm-results-speaker-notes.md').write_text('# Markov NIDS VM pilot\n\n'+'\n\n'.join(f'## {i}. {s[0]}\n\n{s[4]}' for i,s in enumerate(slides,1)))
print(path)
