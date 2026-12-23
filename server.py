from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import re
import requests
from bs4 import BeautifulSoup

app = FastAPI(title="우리교회 대한성서공회 크롤링 API")

http_session = requests.Session()
http_session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
})

chapter_cache = {}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/verse")
def get_verse_range(
    book: str = Query(..., description="성경 권 코드 (예: psa, gen, jhn)"),
    chap: int = Query(..., description="장/편 번호 (예: 30)"),
    start: int = Query(..., description="시작 절 번호 (예: 3)"),
    end: int = Query(..., description="끝 절 번호 (예: 9)"),
):
    cache_key = f"{book}_{chap}"

    if cache_key in chapter_cache:
        results = [v for v in chapter_cache[cache_key] if start <= v["sec"] <= end]
        return {
            "book": book,
            "chap": chap,
            "start": start,
            "end": end,
            "cached": True,
            "verses": results,
        }

    url = (
        f"https://www.bskorea.or.kr/bible/korbibReadpage.php"
        f"?version=GAE&book={book}&chap={chap}&sec={start}&cVersion=&fontSize=15px&fontWeight=normal"
    )

    try:
        response = http_session.get(url, timeout=10)
        response.encoding = "utf-8"
        soup = BeautifulSoup(response.text, "html.parser")

        all_verses = []
        bible_container = soup.select_one("#tdBible1")
        if bible_container:
            for span in bible_container.find_all("span", recursive=False):
                num_el = span.select_one(".number")
                if not num_el:
                    continue
                try:
                    sec_num = int(num_el.get_text(strip=True))
                except ValueError:
                    continue

                num_el.decompose()
                for note_el in span.select(".comment, .D2, .D1, .footnote, sup, a"):
                    note_el.decompose()
                text = " ".join(span.get_text(strip=True).split())
                text = re.sub(r"\d+\)", "", text)
                text = re.sub(r"\s*어떤 사본에는.*$", "", text)
                text = " ".join(text.split())
                all_verses.append({"sec": sec_num, "text": text})

        if all_verses:
            chapter_cache[cache_key] = all_verses

        results = [v for v in all_verses if start <= v["sec"] <= end]

        return {
            "book": book,
            "chap": chap,
            "start": start,
            "end": end,
            "cached": False,
            "verses": results,
        }
    except Exception as e:
        return {"error": str(e), "verses": []}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
