import json,urllib.parse
from pathlib import Path
X=Path(__file__).resolve().parent/'extras'
P=[('Torn Paper','paper editorial documentary type','Cut and torn paper cards step on over the picture at a low frame rate.','Keep one idea per card and leave the face clear.',['#0C1F50','#CFDCF5','#5DE1FB'],.12,'vertical'),
('Headline','type poster music','One heavy word carries the frame and moves with the cut.','Set one word large. Let everything else stay small.',['#14110F','#F6EFE4','#FF5A36'],.08,'horizontal'),
('Case File','editorial documentary screen','Numbered documents, stamps and underlines build an argument.','Reveal evidence in the order it is spoken.',['#1E2A26','#F1EBDD','#D94F30'],.18,'vertical'),
('Light Study','image color','Colour and light move across the product before any lettering.','Let the light finish its move before type arrives.',['#231533','#FFF1DA','#FFB65C'],.05,'horizontal'),
('Collage','music image editorial','Layered photographs shift scale and depth against flat colour.','Overlap three planes and move each at its own speed.',['#123B36','#EAF7EE','#F3C64A'],.21,'vertical'),
('Interface','screen systems','Measured lines, counters and panels explain a process.','Align every element to one grid and animate values, not decoration.',['#10172B','#F4F8FF','#52E0C4'],.24,'horizontal'),
('Court Notes','type editorial','Handwritten marks circle and strike printed words.','Draw a mark only on the word being said.',['#26221F','#FBF6EC','#C8372D'],.15,'vertical'),
('Rhythm','music type','Short type hits land on measured beats and leave space between them.','Hold still for as long as you move.',['#17151E','#FFFFFF','#D4FF4F'],.10,'horizontal')]
X.joinpath('design.json').write_text(json.dumps(dict(
 profiles=[dict(name=n,tags=t.split(),idea=i,example=k+1,rule=r) for k,(n,t,i,r,*_) in enumerate(P)],
 pages=[dict(edges=e,palette=c,axis=a) for *_,c,e,a in P]),indent=1),encoding='ascii')
X.joinpath('legacy_examples.py').write_text('"""The original example scores are not part of this installation."""\nexamples=[]\n')
crew=[('Youssef','Footage'),('Mariam','Creative direction'),('Omar','Shot order'),('Ziad','Sound'),('Nour','Trims'),('Karim','Continuity'),('Salma','Motion design'),('Hany','Grade')]
tint=['#5b8def','#e2718a','#4fb59a','#d9974a','#9b7be0','#4aa3c7','#e06a4e','#8a9a5b']
face=lambda n,c:'data:image/svg+xml,'+urllib.parse.quote(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' fill='{c}'/><text x='32' y='43' font-family='Segoe UI,Arial' font-size='30' font-weight='600' text-anchor='middle' fill='#fff'>{n[0]}</text></svg>",safe='')
X.joinpath('crew.js').write_text('const crew='+json.dumps(crew)+'\nconst faces='+json.dumps([face(n,c) for (n,_),c in zip(crew,tint)])+'\n')
X.joinpath('skills/motion-direction/SKILL.md').write_text('''# Motion direction

Start from the meaning of the shot. Decide what the viewer must understand, then choose the smallest set of elements that makes it clear.

- One idea on screen at a time. A headline of one to four words, with support text only when it adds a fact.
- Protect the face, hands and product. Place type in the quiet area of the frame.
- Pick a material or drawing method and keep it for the whole piece: paper, ink, light, photography, print. Avoid flat rounded panels, generic glows, gradients behind text, outlined 3D lettering and stock icons.
- Contrast scale strongly. Two type sizes are enough.
- Every move needs a reason: reveal, connect, emphasise or clear. Enter fast, settle, hold long enough to read twice, leave cleanly.
- Vary timing between layers. Do not start or end everything on the same frame.
- Arabic is set right to left in one connected run. Never split or letter-space it.
- Use only copy supplied by the user. Do not invent names, numbers, logos or claims.
- Check the first, middle and last frame. Nothing may be cropped, overlapping by accident or unreadable at phone size.

''',encoding='utf8')
