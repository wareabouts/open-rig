from pathlib import Path
import cv2
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import letter, landscape
out=Path('output/pdf/gimbal-tracking-targets.pdf')
c=canvas.Canvas(str(out),pagesize=letter)
c.setTitle('Open Gimbal - marker and camera calibration board')
def text(x,y,s,size=11):
 c.setFont('Helvetica',size);c.drawString(x*mm,y*mm,s)
text(20,260,'OPEN GIMBAL / TRACKING TARGET',18)
text(20,248,'Print at Actual size / 100%. Disable Fit to page.')
text(20,240,'Measure the black marker edge: it must be exactly 50 mm.')
x,y=72,82
c.setStrokeColorRGB(.6,.6,.6);c.setDash(3,3);c.roundRect(x*mm,y*mm,70*mm,140*mm,5*mm);c.setDash()
# Exact vector cells, including the black border. Dictionary 4x4 -> 6x6 cells.
a=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,6)
for row in range(6):
 for col in range(6):
  if a[row,col]==0:
   c.setFillColorRGB(0,0,0);c.rect((x+10+col*50/6)*mm,(y+45+(5-row)*50/6)*mm,50/6*mm,50/6*mm,stroke=0,fill=1)
text(x+9,y+117,'TOP / portrait',10)
text(x+10,y+22,'ArUco 4x4_50 / ID 0',9)
text(x+10,y+15,'Black edge: 50 mm',9)
text(20,62,'Dashed outline: 70 x 140 mm. Keep the white space around the marker.')
text(20,54,'Mount flat on a rigid, balanced target that fits the gimbal clamp.')
text(20,46,'Keep the camera fixed; use diffuse light and avoid glossy lamination.')
c.setStrokeColorRGB(0,0,0);c.line(20*mm,30*mm,70*mm,30*mm)
text(20,23,'50 mm scale check',9)
c.showPage();c.setPageSize(landscape(letter))
text(20,198,'OPEN GIMBAL / CAMERA CALIBRATION',17)
text(20,189,'100% scale. Each square is 20 mm. Mount the entire board flat.',10)
for row in range(7):
 for col in range(10):
  if (row+col)%2==0:c.rect((39+col*20)*mm,(34+row*20)*mm,20*mm,20*mm,fill=1,stroke=0)
text(20,23,'10 x 7 squares / 9 x 6 inner corners. Capture at least 15 varied views.',10)
text(20,16,'Move and tilt the board: left, right, top, bottom, near and far. Keep all corners visible.',10)
c.save();print(out)
