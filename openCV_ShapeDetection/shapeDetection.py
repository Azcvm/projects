# drawing contours in webcam

import cv2
import numpy as np
cap=cv2.VideoCapture(1)
# using different cam


while True:
    ret,frame = cap.read()
    if not ret:
        break

    small=cv2.resize(frame,(640,480))
    gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
    thresh= cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,17,5)
    contours , _= cv2.findContours(thresh,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    # cv2.drawContours(small,[c],-1,(0,0,255),2)

    for c in contours:
        if cv2.contourArea(c)<700:
            continue

        hull = cv2.convexHull(c)
        peri = cv2.arcLength(hull,True)
        approx= cv2.approxPolyDP(hull,0.02*peri,True)

        area=cv2.contourArea(c)
        circularity=4 * np.pi * area / (peri * peri)

        corners=len(approx)
        if circularity > 0.77:
            shapeName = "circle"
            cv2.drawContours(small, [hull], -1, (0,255,0), 2)
        elif corners == 3:
            shapeName = "triangle"
            cv2.drawContours(small, [approx], 0, (0,255,0), 2)
        elif corners == 4:
            shapeName = "rectangle"
            cv2.drawContours(small, [approx], 0, (0,255,0), 2)
        else:
            shapeName = "polygon"
            cv2.drawContours(small, [approx], 0, (0,255,0), 2)

        # cv2.drawContours(small,[approx],0,(0,255,0),2)
        x=approx.ravel()[0]
        y=approx.ravel()[1]-10
        cv2.putText(small,shapeName,(x,y),cv2.FONT_HERSHEY_COMPLEX,1,(255,0,0),2)

        
            

    cv2.imshow("live",small)
    if cv2.waitKey(1) & 0xFF ==ord('q'):
        break


cap.release()
cv2.destroyAllWindows()

