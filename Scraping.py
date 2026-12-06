import csv
import re
import time
from bs4 import BeautifulSoup
import requests

recipe_links = []

for page_num in range(1, 131):
  if page_num == 1:
    scrape_url = "https://www.bbcgoodfoodme.com/recipes/"
  else:
    scrape_url = f"https://www.bbcgoodfoodme.com/recipes/page/{page_num}/"

  response = requests.get(scrape_url, timeout=10)
  DOM_Tree1 = BeautifulSoup(response.text, "html.parser")

  for a in DOM_Tree1.find_all("a", href=True):
    link = a["href"]
    clean_link = link.split("#")[0].split("?")[0].rstrip("/") + "/"
    if (
        clean_link.startswith("https://www.bbcgoodfoodme.com/recipes/")
        and clean_link != "https://www.bbcgoodfoodme.com/recipes/"
        and "/page/" not in clean_link
        and clean_link not in recipe_links
    ):
      recipe_links.append(clean_link)  # بتأكد إن مفيش لينك يتحط مرتين

  time.sleep(0.1)

num_of_recipes = len(recipe_links)
print(f"تم تجميع {num_of_recipes} لينك وصفة بنجاح.")

with open(
    "raw_recipes.csv", "w", newline="", encoding="utf-8-sig"
) as file:
  writer = csv.writer(file)
  writer.writerow([
      "url",
      "title",
      "description",
      "prep_time",
      "cook_time",
      "difficulty",
      "kcal",
      "fat",
      "saturates",
      "carbs",
      "sugars",
      "fibre",
      "protein",
      "salt",
      "num_ingredients",
      "num_steps",
  ])

  for i, link in enumerate(recipe_links, start=1):
    res = requests.get(link, timeout=10)
    DOM_Tree2 = BeautifulSoup(res.text, "html.parser")

    # 1. العنوان والديسكريبشن
    h1_tag = DOM_Tree2.find("h1")
    title = " ".join(h1_tag.text.split()) if h1_tag else None

    p_tag = h1_tag.find_next("p") if h1_tag else None
    description = " ".join(p_tag.text.split()) if p_tag else None

    # 2. البريب تايم والكوك تايم والديفيكالتي
    prep_time = None
    cook_time = None
    difficulty = None
    meta_ul = DOM_Tree2.find("ul", class_="clearfix")
    if meta_ul:
      for li in meta_ul.find_all("li"):
        span = li.find("span", class_="text")
        if span:
          txt = " ".join(span.text.split())
          if "Prep:" in txt:
            prep_part = txt.replace("Prep:", "").strip()
            if "Cook:" in prep_part:
              parts = prep_part.split("Cook:", 1)
              prep_time = parts[0].strip()
              cook_time = parts[1].strip()
            else:
              prep_time = prep_part
          elif "Cook:" in txt and cook_time is None:
            cook_time = txt.split("Cook:", 1)[1].strip()
          elif txt in ["Easy", "Medium", "Hard", "More effort"]:
            difficulty = txt

    # 3. النيوتريشن
    kcal = fat = saturates = carbs = sugars = fibre = protein = salt = None
    nutr_ul = DOM_Tree2.find("ul", class_="nutrition-list")
    if nutr_ul:
      for li in nutr_ul.find_all("li"):
        val_div = li.find("div", class_="text")
        val = " ".join(val_div.text.split()) if val_div else None
        li_txt = " ".join(li.text.split()).lower()
        if "kcal" in li_txt:
          kcal = val
        elif "fat" in li_txt and "saturates" not in li_txt:
          fat = val
        elif "saturates" in li_txt:
          saturates = val
        elif "carbs" in li_txt:
          carbs = val
        elif "sugars" in li_txt:
          sugars = val
        elif "fibre" in li_txt:
          fibre = val
        elif "protein" in li_txt:
          protein = val
        elif "salt" in li_txt:
          salt = val

    # 4. عدد المكونات وعدد الخطوات
    num_ingredients = None
    num_steps = None
    for heading in DOM_Tree2.find_all(["h2", "h3", "h4"]):
      h_txt = " ".join(heading.text.split()).lower()
      if "ingredient" in h_txt:
        ul = heading.find_next(["ul", "ol"])
        if ul:
          num_ingredients = len(ul.find_all("li"))
      elif (
          "method" in h_txt
          or "instruction" in h_txt
          or "step" in h_txt
          or "preparation" in h_txt
      ):
        ol = heading.find_next(["ol", "ul"])
        if ol:
          num_steps = len(ol.find_all("li"))

    writer.writerow([
        link,
        title,
        description,
        prep_time,
        cook_time,
        difficulty,
        kcal,
        fat,
        saturates,
        carbs,
        sugars,
        fibre,
        protein,
        salt,
        num_ingredients,
        num_steps,
    ])

    if i % 50 == 0:
      print(f"تم استخراج {i} من {num_of_recipes} وصفة...")

    time.sleep(0.1)

print("خلصنا يا باشا، الملف raw_recipes.csv جاهز!")