SMART MARKSHEET STUDIO - GITHUB + RENDER (WITHOUT CMD)

1. ZIP ko phone/computer par Extract karein.
2. GitHub.com par login karke New repository banayein. Private repository rakhna behtar hai.
3. Extracted folder ke andar ki files/folders (app.py, requirements.txt, render.yaml, templates, static) GitHub repository mein Upload files se upload karke Commit changes karein. ZIP ko akela upload na karein.
4. Render.com par login karein. New + > Blueprint select karein aur GitHub repository connect karein.
5. Render render.yaml padhega. ADMIN_USERNAME aur ADMIN_PASSWORD ke liye apna strong login set karein.
6. Apply/Deploy karein. Deploy hone par Render aapko website URL dega.

DATA: render.yaml mein 1 GB persistent disk set hai; iske liye Render ka paid plan chahiye. Free hosting par SQLite data restart/deploy ke baad mit sakta hai.
SECURITY: Login enabled hai. Render par ADMIN_USERNAME, ADMIN_PASSWORD zaroor set karein. SECRET_KEY Render generate karega. Aadhaar jaise sensitive student data ko public hosting par rakhne se pehle privacy aur security ka dhyan rakhein.
