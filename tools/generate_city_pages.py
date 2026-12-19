#!/usr/bin/env python3
"""Generate static, indexable city pages for taqsna-maroc.
Each city gets ville/<id>/index.html with crawlable HTML (no JS needed),
canonical URL, AR+FR SEO meta, today's summary + 14-day forecast from
Open-Meteo (fetched at generation time), and links to other cities.
Run: python3 tools/generate_city_pages.py
"""
import json, sys, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
LOCAL_TZ=ZoneInfo("Africa/Casablanca")

BASE = "https://yassin1986.github.io/taqsna-maroc"
ROOT = Path(__file__).resolve().parents[1]

CITIES = [
  ("casablanca","الدار البيضاء","Casablanca","الدار البيضاء سطات","Casablanca-Settat",33.57,-7.59),
  ("rabat","الرباط","Rabat","الرباط سلا القنيطرة","Rabat-Sale-Kenitra",34.02,-6.84),
  ("marrakech","مراكش","Marrakech","مراكش اسفي","Marrakech-Safi",31.63,-8.0),
  ("agadir","أكادير","Agadir","سوس ماسة","Souss-Massa",30.42,-9.59),
  ("tanger","طنجة","Tanger","طنجة تطوان الحسيمة","Tanger-Tetouan",35.77,-5.83),
  ("fes","فاس","Fes","فاس مكناس","Fes-Meknes",34.03,-4.97),
  ("meknes","مكناس","Meknes","فاس مكناس","Fes-Meknes",33.89,-5.55),
  ("oujda","وجدة","Oujda","الشرق","Oriental",34.68,-1.91),
  ("kenitra","القنيطرة","Kenitra","الرباط سلا القنيطرة","Rabat-Sale-Kenitra",34.25,-6.57),
  ("tetouan","تطوان","Tetouan","طنجة تطوان الحسيمة","Tanger-Tetouan",35.59,-5.36),
]

DAY_AR=["الأحد","الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت"]
DAY_FR=["Dimanche","Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi"]

def cond(code):
    m={0:("صافي","Dégagé"),1:("غائم جزئيا","Partiellement nuageux"),2:("غائم جزئيا","Partiellement nuageux"),3:("غائم","Nuageux"),45:("ضباب","Brouillard"),48:("ضباب","Brouillard"),51:("رشة خفيفة","Bruine"),53:("رشة خفيفة","Bruine"),61:("مطر","Pluie"),63:("مطر","Pluie"),65:("مطر غزير","Pluie forte"),71:("ثلج","Neige"),80:("زخات مطرية","Averses"),95:("عاصفة","Orage")}
    return m.get(code,("غائم جزئيا","Partiellement nuageux"))


CITY_INTRO = {
  "casablanca": {
    "ar": "الدار البيضاء مدينة ساحلية على الأطلسي، والطقس فيها متقلّب بين رطوبة البحر ورياح المحيط: صباح ضبابي غالبا، والنهار كيتنقّى تدريجيا. الهواء الرطب كيأثر على الحرارة المحسوسة فالليل والصباح، وهادشي علاش الصفحة كتوريك الرطوبة والهبات مع الحرارة.",
    "fr": "Casablanca, ville côtière sur l\u2019Atlantique, alterne humidité marine et vent : brouillard le matin, éclaircies en journée. L\u2019humidité influence la température ressentie la nuit et le matin."
  }
}

def city_intro(cid, name_ar, name_fr, region_ar, region_fr, ctemp, cond_ar, day_high, day_low):
    t = CITY_INTRO.get(cid)
    if t:
        return t["ar"] + " " + t["fr"]
    return f"أحوال {name_ar} اليوم ({region_ar}) تتغير بسرعة: {ctemp} — {cond_ar}، العظمى {day_high} والصغرى {day_low}. تابع التفاصيل والتوقعات 14 يومًا أدناه. Météo {name_fr} aujourd\u2019hui : {ctemp}, max {day_high} min {day_low}."

def city_faq(cid, name_ar, name_fr, ctemp, cond_ar, cond_fr, rain_p, day_high, day_low, wind, hum, today):
    return f"""<section class="card">
<h2>أسئلة شائعة · FAQ — {esc(name_ar)}</h2>
<p><strong>واش الطقس ف{name_ar} دابا دقيق؟</strong><br>هاد الصفحة مولّدة من بيانات <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a> بتاريخ {esc(today)}: الحرارة الآن {ctemp} ({esc(cond_ar)} / {esc(cond_fr)})، الرطوبة {hum} والرياح {wind}. لآخر لحظة، تابع النسخة الحية من الرئيسية.</p>
<p><strong>شنو العظمى والصغرى اليوم؟ / Quelle est la max/min aujourd\u2019hui ?</strong><br>العظمى {day_high} والصغرى {day_low} بتاريخ {esc(today)}. التوقعات 14 يومًا فالجدول أعلاه كتوريك كل نهار بالتفصيل.</p>
<p><strong>واش غادي يطيح المطر؟ / Va-t-il pleuvoir ?</strong><br>احتمال المطر اليوم {rain_p} حسب <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a>. إلا كان احتمال مرتفع، خد معاك مظلة فالنهار والسفر.</p>
</section>"""

def fetch(lat,lon):
    q=urllib.parse.urlencode({
        "latitude":lat,"longitude":lon,
        "current":"temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m,pressure_msl,precipitation,visibility,cloud_cover,is_day",
        "daily":"weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,snowfall_sum,sunrise,sunset,wind_speed_10m_max,wind_gusts_10m_max,uv_index_max",
        "hourly":"temperature_2m,precipitation_probability,weather_code,wind_speed_10m,relative_humidity_2m",
        "timezone":"Africa/Casablanca","forecast_days":14})
    req=urllib.request.Request(f"https://api.open-meteo.com/v1/forecast?{q}",headers={"User-Agent":"taqsna-generator/1.0"})
    with urllib.request.urlopen(req,timeout=20) as r:
        return json.load(r)

def esc(s): return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")

def _isnum(v):
    return isinstance(v,(int,float)) and v==v
def d0s(v,suf=""):
    return (str(round(v))+suf) if _isnum(v) else "—"
def d1s(v,suf=""):
    return (str(round(v*10)/10)+suf) if _isnum(v) else "—"
def _get0(seq,i=0):
    try:
        v=seq[i]
    except Exception:
        return None
    return v if _isnum(v) else None
def _time5(v):
    return v[11:16] if isinstance(v,str) and len(v)>=16 else "—"

STYLE="""
*{box-sizing:border-box}body{margin:0;font-family:system-ui,Tahoma,Arial,sans-serif;background:#f0f9ff;color:#0f172a;line-height:1.7}
a{color:#0369a1}.wrap{max-width:860px;margin:0 auto;padding:16px}
.top{display:flex;justify-content:space-between;align-items:center;padding:12px 2px}.brand{font-weight:900;font-size:20px}
.hero{background:linear-gradient(135deg,#075985,#0284c7 55%,#38bdf8);color:#fff;border-radius:20px;padding:22px;margin:8px 0}
.h1{font-size:28px;margin:6px 0}.card{background:#fff;border:1px solid #e0f2fe;border-radius:16px;padding:16px;margin:14px 0}
table{width:100%;border-collapse:collapse}th,td{padding:9px;text-align:start;border-bottom:1px solid #f1f5f9}
.tblwrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
.alert{background:#fef3c7;border:1px solid #fde68a;padding:8px 12px;border-radius:999px;font-weight:800;display:inline-block;margin:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.pill{background:#f0f9ff;padding:10px;border-radius:12px}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chip{background:#fff;border:1px solid #7dd3fc;padding:7px 13px;border-radius:999px;font-weight:800}
small{color:#475569}
.ad-banner-160x300{width:160px;height:300px;margin:18px auto;display:flex;align-items:center;justify-content:center;border:2px dashed #7dd3fc;border-radius:12px;background:#f0f9ff;color:#0369a1;padding:0;text-align:center;box-sizing:content-box;overflow:visible}
.ad-banner-wrap{display:flex;justify-content:center}
.share-row{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.share-btn{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:8px 14px;border-radius:999px;font-weight:800;text-decoration:none}
.share-wa{background:#22c55e;color:#052e16}
.share-copy{background:#fff;color:#075985;border:1px solid #7dd3fc;cursor:pointer;font-family:inherit;font-size:14px}
"""

COPY_SCRIPT = "<script>document.querySelectorAll('[data-copy-link]').forEach(function(b){b.addEventListener('click',function(){var u=b.getAttribute('data-copy-link');function done(){var o=b.textContent;b.textContent='✅ تنسخ';setTimeout(function(){b.textContent=o;},1800);}function fallback(){var ta=document.createElement('textarea');ta.value=u;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done();}catch(e){}document.body.removeChild(ta);}if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(u).then(done).catch(fallback);}else{fallback();}});});</script>"

def city_html(cid,name_ar,name_fr,region_ar,region_fr,lat,lon,data,cities):
    cur=data.get("current") or {}
    daily=data.get("daily") or {}
    ctemp_v=cur.get("temperature_2m"); ctemp=d0s(ctemp_v,"°")
    feels=d0s(cur.get("apparent_temperature"),"°")
    hum_v=cur.get("relative_humidity_2m"); hum=d0s(hum_v,"%")
    wind_v=cur.get("wind_speed_10m"); wind=d0s(wind_v," km/h")
    gust_v=cur.get("wind_gusts_10m"); gust=d0s(gust_v," km/h")
    precip_v=cur.get("precipitation"); precip=d1s(precip_v," مم")
    code_v=cur.get("weather_code")
    cond_ar,cond_fr=cond(code_v) if _isnum(code_v) else ("غير متاحة","Indisponible")
    day_high_v=_get0(daily.get("temperature_2m_max")); day_high=d0s(day_high_v,"°")
    day_low_v=_get0(daily.get("temperature_2m_min")); day_low=d0s(day_low_v,"°")
    sunrise=_time5((daily.get("sunrise") or [None])[0])
    sunset=_time5((daily.get("sunset") or [None])[0])
    rain_p_v=_get0(daily.get("precipitation_probability_max")); rain_p=d0s(rain_p_v,"%")
    alerts=[]
    if (_isnum(hum_v) and hum_v>=85) or code_v in (45,48):
        alerts.append("تنبيه ضباب: رطوبة مرتفعة — خذ حذرك في الطريق مبكرا / Alerte brouillard : humidité élevée")
    if _isnum(gust_v) and gust_v>=30:
        alerts.append("تنبيه رياح: هبات تصل إلى {} كم/س — انتبه قرب البحر والطرق / Alerte vent : rafales jusqu'à {} km/h".format(int(gust_v),int(gust_v)))
    alert_html="".join(f'<span class="alert">{esc(a)}</span>' for a in alerts)
    # 14-day rows
    rows=[]
    times=daily.get("time",[])[:14]; highs=daily.get("temperature_2m_max",[])[:14]; lows=daily.get("temperature_2m_min",[])[:14]
    codes=daily.get("weather_code",[])[:14]; rain=daily.get("precipitation_probability_max",[])[:14]
    psum=daily.get("precipitation_sum",[])[:14]; gusts=daily.get("wind_gusts_10m_max",[])[:14]; snow=daily.get("snowfall_sum",[])[:14]
    for i in range(min(14,len(times))):
        dt=datetime.strptime(times[i],"%Y-%m-%d")
        wd=dt.weekday()  # Mon=0
        fr_idx=(wd+1)%7
        _code=codes[i] if i<len(codes) else None
        ca,cf=cond(_code) if _isnum(_code) else ("غير متاحة","Indisponible")
        rows.append(f"<tr><td>{esc(DAY_AR[fr_idx])} · {esc(DAY_FR[fr_idx])} {times[i]}</td><td>{ca} / {cf}</td><td>{d0s(_get0(highs,i),'°')} / {d0s(_get0(lows,i),'°')}</td><td>{d0s(_get0(rain,i),'%')}</td><td>{d1s(_get0(psum,i),' mm')}</td><td>{d0s(_get0(gusts,i),' km/h')}</td><td>{d1s(_get0(snow,i),' cm')}</td></tr>")
    daily_html="\n".join(rows) if rows else "<tr><td>—</td></tr>"
    others=", ".join(f'<a class="chip" href="../{c[0]}/">{esc(c[1])}</a>' for c in cities if c[0]!=cid)
    today=(cur.get("time") or "")[:10]
    canonical=f"{BASE}/ville/{cid}/"
    title=f"طقس {name_ar} اليوم | Météo {name_fr} aujourd'hui — طقسنا المغرب"
    desc=(f"طقس {name_ar} اليوم: {ctemp} ({cond_ar})، العظمى {day_high} والصغرى {day_low}. "
          f"أحوال الطقس في {name_ar} وتوقعات الطقس المغرب 14 يومًا. "
          f"Météo {name_fr} aujourd'hui : {ctemp} ({cond_fr}), max {day_high} min {day_low}. Temps {name_fr}, prévisions 14 jours. Open-Meteo.")
    share_text = (
        f"🌤️ طقس {name_ar} اليوم: {ctemp} ({cond_ar})\n"
        f"العظمى {day_high} · الصغرى {day_low}\n"
        f"☔ المطر: {rain_p} · 🌬️ الرياح: {wind}\n"
        f"{canonical}"
    )
    wa_url = "https://wa.me/?text=" + urllib.parse.quote(share_text, safe="")
    share_html = f'''<div class="share-row"><a class="share-btn share-wa" href="{wa_url}" target="_blank" rel="noopener">💬 شارك في واتساب</a><button type="button" class="share-btn share-copy" data-copy-link="{canonical}">📋 نسخ الرابط</button></div>'''
    return f"""<!doctype html><html lang="ar" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article"><meta property="og:url" content="{canonical}">
<meta name="robots" content="index,follow">
<style>{STYLE}</style></head><body><div class="wrap">
<header class="top"><span class="brand">⛅ طقسنا المغرب</span><a href="{BASE}/">← الرئيسية</a></header>
<section class="hero">
<h1 class="h1">طقس {esc(name_ar)} اليوم</h1>
<p><strong>Météo {esc(name_fr)} aujourd'hui :</strong> {ctemp} — {esc(cond_ar)} / {esc(cond_fr)}</p>
<p>العظمى {day_high} · الصغرى {day_low} · {today}</p>
<div>{alert_html}</div>
{share_html}
</section>
<section class="card">
<h2>تفاصيل اليوم · Détails du jour</h2>
<div class="grid">
<div class="pill">الحرارة الآن<br><strong>{ctemp}</strong> (محسوسة {feels})</div>
<div class="pill">الرطوبة والرياح<br><strong>{hum}</strong> · {wind} (هبات {gust})</div>
<div class="pill">المطر<br><strong>{rain_p}</strong> · {precip}</div>
<div class="pill">الشروق والغروب<br><strong>{sunrise}</strong> → <strong>{sunset}</strong></div>
</div>
<p><small>بيانات <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a> مولّدة في {datetime.now(LOCAL_TZ).strftime('%Y-%m-%d %H:%M Africa/Casablanca')} — هذه صفحة ثابتة قابلة للفهرسة، لآخر لحظة تابع النسخة الحية: <a href="{BASE}/#/ville/{cid}">طقس {esc(name_ar)} الحي</a></small></p>
<p><small>وقت الحالي من Open-Meteo: {esc(cur.get("time") or "—")} (Africa/Casablanca) · اسم النموذج: غير متاح في رد Open-Meteo · توقعات 14 يومًا من تاريخ التوليد</small></p>
</section>
<section class="card">
<h2>شنو خاص بـ{esc(name_ar)}؟ · À propos de {esc(name_fr)}</h2>
<p>{esc(city_intro(cid, name_ar, name_fr, region_ar, region_fr, ctemp, cond_ar, day_high, day_low))}</p>
<p><small>المنطقة: {esc(region_ar)} · Région : {esc(region_fr)} — بيانات <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a>، توقت Africa/Casablanca.</small></p>
</section>
{city_faq(cid, name_ar, name_fr, ctemp, cond_ar, cond_fr, rain_p, day_high, day_low, wind, hum, today)}
<section class="card">
<h2>توقعات 14 يومًا في {esc(name_ar)} · Prévisions 14 jours — {esc(name_fr)}</h2>
<div class="tblwrap"><table><thead><tr><th>اليوم · Jour</th><th>السماء · Ciel</th><th>العظمى / الصغرى</th><th>المطر</th><th>كمية المطر</th><th>هبات قصوى</th><th>ثلج</th></tr></thead><tbody>
{daily_html}
</tbody></table></div>
<p><small>توقعات الطقس المغرب 14 يومًا: <a href="{BASE}/">طقسنا المغرب</a></small></p>
</section>
<section class="card"><div class="ad-banner-wrap"><div class="ad-banner-160x300" data-ad-placement="32639355"><script>atOptions = {{'key':'83269516cc1dd11cd384e08c23397f25','format':'iframe','height':300,'width':160,'params':{{}}}};</script><script data-cfasync="false" src="https://bicea.org/22/83269516cc1dd11cd384e08c23397f25"></script></div></div></section>
<section class="card"><p><a href="{BASE}/#map">🗺️ شوف خريطة المغرب · Voir la carte du Maroc</a></p></section>
<section class="card">
<h2>مدن قريبة · Villes proches</h2>
<div class="chips">{others}</div>
</section>
<footer><small>طقسنا المغرب — Taqsna Maroc · Yassin Essaih · <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a> · <a href="{BASE}/">Meteo Maroc</a></small></footer>
</div>{COPY_SCRIPT}</body></html>
"""

def main():
    out_sitemap=["<?xml version=\"1.0\" encoding=\"UTF-8\"?>",'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        f'  <url><loc>{BASE}/</loc><changefreq>hourly</changefreq><priority>1.0</priority></url>']
    created=[]; failures=[]
    for c in CITIES:
        cid,name_ar,name_fr,region_ar,region_fr,lat,lon=c
        try:
            print(f"fetching {cid}...")
            data=fetch(lat,lon)
            html=city_html(*c,data,CITIES)
            d=ROOT/"ville"/cid
            d.mkdir(parents=True,exist_ok=True)
            (d/"index.html").write_text(html,encoding="utf-8")
            created.append(f"ville/{cid}/index.html")
            today_str=(data.get('current') or {}).get('time','')[:10]
            out_sitemap.append(f'  <url><loc>{BASE}/ville/{cid}/</loc><lastmod>{today_str}</lastmod><changefreq>daily</changefreq><priority>0.9</priority></url>')
        except Exception as e:
            failures.append(cid)
            print(f"ERROR: failed to generate {cid}: {e}", file=sys.stderr)
            continue
    out_sitemap.append("</urlset>")
    (ROOT/"sitemap.xml").write_text("\n".join(out_sitemap)+"\n",encoding="utf-8")
    print("created:",created)
    print(f"sitemap updated: {len(created)} cities")
    if failures:
        print(f"failures (skipped, previous pages kept): {failures}", file=sys.stderr)

if __name__=="__main__":
    main()
