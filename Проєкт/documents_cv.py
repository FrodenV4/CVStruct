from parser_cv import ROOT, read_file

# Same five fields as benchmark.py. Role is the heading, not the latest job title.
gold = [
 ("01_Taras.pdf","Тарас Мельник","Backend Developer","Дніпро","taras.m@example.org","Python,Django,PostgreSQL,Docker,Redis,Git"),
 ("02_Maya.pdf","Maya Chen","Product Designer","Bristol","maya@example.org","Figma,Prototyping,User research,Design systems,Accessibility"),
 ("03_Iryna.png","Ірина Бондар","Координаторка проєктів","Чернівці","iryna.bondar@example.org","Excel,Trello,Google Sheets,Canva")
]

def documents():
    for file,name,role,city,mail,skills in gold:
        text,ocr = read_file(file, (ROOT/"examples"/file).read_bytes())
        yield text,dict(name=[name],role=[role],location=[city],email=[mail],skills=skills.split(","))
