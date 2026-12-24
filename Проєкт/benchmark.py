"""Reproducible micro-averaged benchmark on synthetic profiles."""


cases = [
    ("Олена Коваль","Python Developer","Львів","Python, Git, Docker"),
    ("Alex Taylor","Data Analyst","London","SQL, Tableau, Excel"),
    ("Ірина Петренко","UX Designer","Київ","Figma, Sketch"),
    ("Sam Lee","QA Engineer","Toronto","Java, Selenium"),
    ("Максим Бойко","Архітектор","Одеса","AutoCAD, Revit"),
    ("Avery Hall","Research Fellow","Boston","R, Julia"),
    ("Анна Левченко","Бухгалтер","Харків","Excel, SAP"),
    ("Noah Adams","Product Owner","Dublin","Jira, Scrum"),
    ("Юлія Гай","Тестувальник","Суми","Postman, SQL"),
    ("Robin Bell","Software Engineer","Berlin","Go, Linux"),
    ("Віра Шевчук","Редактор","Луцьк","Word, InDesign"),
    ("Jordan King","Web Developer","Oxford","HTML, CSS, JavaScript")
]


def fixtures():
    for i, (name, role, city, skills) in enumerate(cases):
        email = f"cv{i}@example.org"
        if i < 4:
            text = f"{name}\n{role}\nLocation: {city}\n{email}\nSkills: {skills}"
        elif i < 8:
            text = f"{name}\n{role} | {city}\n{email}\n{skills}"
        elif i % 2:
            text = f"My name is {name}. I live in {city}.\nI work as a {role}.\nI use {skills}.\nEmail: {email}"
        else:
            text = f"Мене звати {name}. Моє місто — {city}.\nПосада: {role}\nПрацюю з {skills}.\nEmail: {email}"
        yield text, dict(name=[name], role=[role], location=[city], email=[email], skills=skills.split(", "))


    for i in range(42):
        j = i % 12
        name = cases[j][0].split()[0]+" "+cases[(j+2+2*(i//12))%12][0].split()[-1]
        role, city, skills = cases[(j+4)%12][1], cases[(j+6)%12][2], cases[(j+4)%12][3]
        email = f"profile.{i}@example.org"
        phone = f"+1 202 555 01{i:02}"
        uk = i%2==0
        title, town, tech, about = ("Посада","Місто","Навички","Про мене") if uk else ("Position","City","Skills","Summary")
        style = (i//2)%4
        if style == 0:
            text = f"{name}\n{title}: {role}\n{town}: {city}\n{email} | {phone}\n{tech}: {skills}"
        elif style == 1:
            text = f"{name}\n{role} • {city}\n{phone}\n{tech}\n{skills.replace(', ', ' | ')}\n{about}\n{email}"
        elif style == 2:
            text = f"{name}\n{email}\n{role}\n{town}: {city}\n{tech}: {skills}\n{about}\n{phone}"
        else:
            text = f"{name} — {role}\n{town}: {city}\n{phone} • {email}\n{skills}"
        yield text, dict(name=[name], role=[role], location=[city], email=[email], skills=skills.split(", "))


if __name__ == "__main__":
    from evaluate import evaluate
    evaluate(fixtures(),"development")
