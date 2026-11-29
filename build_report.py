from pathlib import Path
import json,csv
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from svglib.svglib import svg2rlg
root=Path(__file__).resolve().parent; d=json.loads((root/'outputs/score_summary.json').read_text()); b=d['baseline']; f=d['final']
styles=getSampleStyleSheet(); navy=colors.HexColor('#18334B'); teal=colors.HexColor('#006B70'); muted=colors.HexColor('#526578'); light=colors.HexColor('#EAF1F3')
styles.add(ParagraphStyle(name='DocTitle',fontName='Helvetica-Bold',fontSize=24,leading=28,textColor=navy,spaceAfter=8))
styles.add(ParagraphStyle(name='SectionTitle',fontName='Helvetica-Bold',fontSize=15,leading=19,textColor=navy,spaceBefore=13,spaceAfter=7))
styles.add(ParagraphStyle(name='BodyX',fontName='Helvetica',fontSize=10.5,leading=15,spaceAfter=7,textColor=navy))
styles.add(ParagraphStyle(name='SmallX',fontName='Helvetica',fontSize=9,leading=13,spaceAfter=6,textColor=muted))
styles.add(ParagraphStyle(name='Kicker',fontName='Helvetica-Bold',fontSize=10,leading=14,spaceAfter=7,textColor=teal))
flow=[]
def para(t,style='BodyX'): flow.append(Paragraph(t,styles[style]))
def head(t): para(t,'SectionTitle')
def table(rows,widths):
 t=Table(rows,colWidths=widths,hAlign='LEFT',repeatRows=1); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTNAME',(0,1),(-1,-1),'Helvetica'),('FONTSIZE',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,light]),('VALIGN',(0,0),(-1,-1),'TOP')])); flow.append(t); flow.append(Spacer(1,7))
para('CO3061  /  INTRODUCTION TO ARTIFICIAL INTELLIGENCE  /  HW3','Kicker')
para('Class scheduling using a genetic algorithm','DocTitle')
para('Bonus professor preferences, qualifications and room availability','SmallX')
head('1. Problem formulation')
para('Construct a weekly timetable for 60 courses, 480 sections, 960 sessions, 60 professors and 35 rooms over five days with six slots per day. Each course has eight sections and each section has two sessions. Room and registration size categories are 0, 1 and 2. The goal is to minimize soft penalties while satisfying every hard constraint.')
head('2. Decision variables and dataset')
para('Each section has one teacher and a pair of placements (day, slot, room). The teacher is a decision variable, not a fixed section attribute. Both meetings of a section share its professor. A professor record contains six qualified courses (their original course plus five randomly sampled others) and an ordered top-three favorite list sampled from those six. The ranking is recorded; any of the three favorites counts equally for Bonus 1.')
para('A constructive baseline assigns eight sections to each original professor, giving 16 sessions per professor. Five non-adjacent day pairs distribute 192 sessions per day, or 32 per slot; room choices are distinct within a slot. Registration sizes are sampled within the capacity of both allocated rooms. Thirty room/time cells are randomly closed from the 90 cells unused by the baseline, so the instance remains feasible. These are synthetic closures, not real university reservation records.')
head('3. Hard constraints')
para('All sections must have exactly two sessions on distinct, non-adjacent days. Every session must use a valid time and a room with adequate capacity that is open at that time. No room, section or professor may have simultaneous conflicting sessions. A professor may teach at most 20 sessions per week. Every assigned professor must exist and be qualified for the section course (Bonus 2). Invalid candidates are rejected, rather than assigned a soft cost.')
head('Group members and contributions')
para('Full names and contribution percentages: [to be completed by the group before submission]. No member information was supplied.','SmallX')
flow.append(PageBreak())
para('METHOD  /  FITNESS AND SEARCH','Kicker')
head('4. Fitness function')
para('For a feasible schedule, minimize F = G + S + M + R + 10U. The original four penalties have unit weights; U counts professors who teach none of their three favorite courses. Lower is better.')
rows=[['Term','Definition'],['G','Missing days between first and last teaching day, plus'],['','empty slots between first and last session of each day.'],['S','Professor-days containing both morning and afternoon sessions.'],['M','For each course, the smaller of morning/afternoon session counts.'],['R','Sum of room size minus section registration size per session.'],['U','Number of professors assigned no favorite course.']]; table(rows,[42,453])
para('Weight 10 gives a missing favorite ten times the cost of a single unit of the other objectives. The four original penalties sum to 1,375 in the baseline, so a unit weight would give relatively little influence to one professor. This is a design choice, not a proven optimal weight; a soft objective does not guarantee full coverage on every run.')
head('5. Genetic algorithm')
para('<b>Initialization:</b> Keep the original feasible baseline and create 29 variants with 20 mutation calls each. A preference-aware seed step then tries to assign a favorite section to each unsatisfied professor. It uses spare load capacity and existing room/time bundles, rejects timetable collisions, and never removes the last favorite of a satisfied donor. This additional initialization step addresses sparse mutual qualifications.')
para('<b>Selection and crossover:</b> Tournament selection (size 3), elitism (one best individual), and inheritance of approximately one quarter of complete section genes from a second parent. A gene includes both placements and the professor. Each inheritance attempt is checked atomically for feasibility.')
para('<b>Mutation:</b> Two calls per offspring, with up to 24 attempts per call. Each attempt selects a single-session move (35%), a two-section single-session swap (35%), or a teacher swap (30%). Teacher swap exchanges the teachers and both placement bundles of two sections; it preserves the teacher schedules, loads and occupied room/time cells. The swap still needs mutual qualifications and suitable room sizes. Candidate lists use sorted course sets for reproducibility.')
para('<b>Feasibility:</b> The transactional replacement function checks room size, availability, separated days, qualification, load and occupancy. Rejected changes leave placements, teachers and all indexes untouched.')
flow.append(PageBreak())
para('RESULTS  /  SEED 42','Kicker')
head('6. Experiment and measured results')
para('Data seed 42; GA seed 42; population 30; 100 generations. Dataset fixed as dataset_bonus.json. Generation 0 is the best member of the initialized population, not the original baseline.')
rows=[['Metric','Baseline','Final']]
for key,label in [('professor_gaps','Professor gaps'),('professor_split_days','Professor split days'),('course_half_day_mismatches','Course half-day mismatches'),('room_size_excess','Room size excess'),('favorite_penalty','Favorite penalty (10 x U)')]: rows.append([label,str(b['soft_penalties'][key]),str(f['soft_penalties'][key])])
rows += [['Total soft penalty',str(b['soft_score']),str(f['soft_score'])],['Professors with a favorite','38 / 60','60 / 60'],['Hard violations','0','0'],['Unqualified sections / closed-room sessions','0 / 0','0 / 0']]
table(rows,[315,90,90]); para('Total penalty fell by 331 points (20.75%). All 480 sections and 960 sessions remain scheduled. Teacher assignments changed for 97 sections; 30 closed cells across 21 rooms were respected. All 60 professors received a favorite course.','BodyX')
drawing=svg2rlg(str(root/'outputs/fitness.svg')); scale=430/drawing.width; drawing.scale(scale,scale); drawing.width*=scale; drawing.height*=scale; flow.append(drawing)
flow.append(PageBreak())
para('VERIFICATION  /  REPRODUCIBILITY','Kicker')
head('7. Final timetable and validation')
para('The complete final timetable is provided in outputs/final_timetable.csv (960 session rows). The extract below illustrates the format; the CSV is the authoritative full schedule. Each row records the section, course, assigned professor, session, day, slot, room and both size categories.')
with (root/'outputs/final_timetable.csv').open() as fh:
 r=csv.DictReader(fh); rows=[['Section','Professor','Day','Slot','Room','Sizes*']]
 for i,row in enumerate(r):
  if i==8: break
  rows.append([row['section_id'],row['professor_id'],row['day'],row['slot'],row['room_id'],row['section_size']+'/'+row['room_size']])
table(rows,[105,90,60,60,85,95]); para('*Section size / room size.','SmallX')
para('The exported CSV was reloaded and checked against the in-memory best solution: teacher mappings, placements and all five score components matched. The full validator found zero hard violations. Five regression tests passed, including deliberate unqualified-teacher and closed-room proposals, rejection without state changes, swap invariants, and dataset/CSV round trips. A second run with PYTHONHASHSEED=123 generated byte-identical output files.')
head('8. Reproduction and limitations')
para('Run with Python 3.10 or newer (standard library only):','BodyX')
para('python main.py --dataset dataset_bonus.json --data-seed 42<br/>--seed 42 --population 30 --generations 100<br/>python -m unittest -v','SmallX')
para('The optimization is heuristic; the final score is not a proven global optimum. The selected favorite weight and closure count are modeling choices. Other instances or random seeds may yield incomplete favorite coverage. All output artifacts and the dataset are included in the project folder.')
para('Source: CO3061 Homework 3 assignment, Class Scheduling using Genetic Algorithm, pp. 1–2.','SmallX')
def footer(canvas,doc):
 canvas.setStrokeColor(light); canvas.line(48,44,547,44); canvas.setFont('Helvetica',9); canvas.setFillColor(muted); canvas.drawString(48,31,'CO3061  |  HW3  |  Bonus timetable'); canvas.drawRightString(547,31,str(doc.page))
SimpleDocTemplate(str(root/'report.pdf'),pagesize=(595.28,841.89),leftMargin=50,rightMargin=50,topMargin=44,bottomMargin=58,title='HW3 Bonus Class Scheduling',author='CO3061 group').build(flow,onFirstPage=footer,onLaterPages=footer)
