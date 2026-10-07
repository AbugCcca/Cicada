"""Original, small course PDFs for cross-discipline boundary verification."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

ROOT=Path(__file__).resolve().parents[1]
COURSES={
 'mechanics':('PHYSICS / FORCES AND MOTION',[
  ('Net force and acceleration',[
   ('Newton\'s second law','For an object with constant mass, net force equals mass multiplied by acceleration: F_net = m a. Force is measured in newtons, mass in kilograms, and acceleration in metres per second squared. The direction of acceleration is the direction of the net force.'),
   ('A worked example','A 2 kg cart experiences a net force of 6 N. Its acceleration is 3 m/s^2. If its mass doubles while the net force stays at 6 N, its acceleration becomes 1.5 m/s^2. Doubling mass does not double acceleration when the force is held constant.'),
   ('An important distinction','Zero net force means zero acceleration. An object may still move at constant velocity. Individual forces can be nonzero and balance each other; zero net force does not mean that no forces act.')]),
  ('Free-body diagrams and an investigation',[
   ('Account for every relevant force','For horizontal motion, subtract opposing friction from the applied pull. A 1 kg cart pulled with 5 N against 2 N of friction has a horizontal net force of 3 N and an acceleration of 3 m/s^2. Use the net force, not the pull alone, in Newton\'s second law.'),
   ('Project requirements','Compare cart acceleration at two loads while controlling applied force. Draw and label a free-body diagram, explain how friction affects the result, and distinguish measured quantities from assumptions. Assign responsibility for force analysis, motion measurements, and uncertainty discussion in your own project plan.'),
   ('Discussion prompt','If measured acceleration is lower than an ideal prediction, what evidence would help you decide whether friction or measurement uncertainty contributed? Do not claim a cause solely because the result differs.')])]),
 'cell-biology':('BIOLOGY / MEMBRANES AND OSMOSIS',[
  ('Water movement across a membrane',[
   ('Osmosis','Osmosis is the net movement of water through a selectively permeable membrane. At equal pressure, when a solute cannot cross the membrane, water moves from the more dilute solution toward the more concentrated solution. This statement concerns water movement, not the movement of that solute.'),
   ('Dynamic equilibrium','In isotonic conditions there is no net movement of water. Water molecules still move in both directions. No net movement does not mean that all molecular motion stops.'),
   ('Use precise comparisons','Hypotonic and hypertonic describe the external solution relative to the cell. A hypotonic external solution promotes net water entry; a hypertonic external solution promotes net water loss under the stated membrane conditions.')]),
  ('Plant cells and an investigation',[
   ('The role of the cell wall','In a hypotonic solution a plant cell takes up water and becomes turgid. The cell wall resists expansion. In a sufficiently hypertonic solution, water loss can cause plasmolysis, in which the membrane pulls away from the wall. Do not treat the cell wall as the selectively permeable membrane.'),
   ('Project requirements','Compare the change in mass of equal-sized potato cylinders across three solution concentrations. Keep immersion time and temperature consistent. Calculate percentage mass change and explain the pattern using osmosis. Assign responsibilities for preparation, measurement, and interpretation in your own project plan.'),
   ('Evidence and limitations','Changes in mass provide evidence about net water movement in this investigation. They do not directly measure the motion of each water molecule or establish whether every cell remains viable. Identify uncontrolled variables before drawing a strong conclusion.')])])
}

def build():
 out=ROOT/'examples'/'disciplines';out.mkdir(parents=True,exist_ok=True)
 for name,(course,pages) in COURSES.items():
  pdf=canvas.Canvas(str(out/f'{name}.pdf'),pagesize=(595,842));pdf.setTitle(course)
  for index,(title,sections) in enumerate(pages,1):
   pdf.setFillColor(HexColor('#23644e'));pdf.rect(0,813,595,29,fill=1,stroke=0)
   pdf.setFillColor(HexColor('#23644e'));pdf.setFont('Helvetica-Bold',10);pdf.drawString(48,782,course)
   pdf.setFillColor(HexColor('#223b32'));pdf.setFont('Helvetica-Bold',22);pdf.drawString(48,740,title)
   y=698
   for heading,body in sections:
    pdf.setFillColor(HexColor('#23644e'));pdf.setFont('Helvetica-Bold',12);pdf.drawString(48,y,heading);y-=23
    pdf.setFillColor(HexColor('#34493f'));pdf.setFont('Helvetica',11)
    for line in simpleSplit(body,'Helvetica',11,496):pdf.drawString(48,y,line);y-=17
    y-=29
   pdf.setStrokeColor(HexColor('#d9e7df'));pdf.line(48,66,547,66)
   pdf.setFillColor(HexColor('#657b6e'));pdf.setFont('Helvetica',9);pdf.drawString(48,46,'CICADA / Original teaching material for verification');pdf.drawRightString(547,46,f'{index} / {len(pages)}')
   pdf.showPage()
  pdf.save();print(out/f'{name}.pdf')

if __name__=='__main__':build()
