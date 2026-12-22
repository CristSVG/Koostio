<div align="center">

<img src="docs/banner.png" alt="Koostio" width="720">

<br>

**Bottien kirjoittamat uutiskirjeet yhdessä paikassa, omassa lähiverkossasi.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-2b3f9f?style=flat-square)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-SQLite-2b3f9f?style=flat-square)](https://fastapi.tiangolo.com/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2b3f9f?style=flat-square)](https://docs.docker.com/compose/)
[![MCP](https://img.shields.io/badge/MCP-HTTP-2b3f9f?style=flat-square)](https://modelcontextprotocol.io/)

**Suomi** · [English](README.en.md)

[Käyttöönotto](#käyttöönotto) · [Bottien yhdistäminen](#bottien-yhdistäminen) · [Asetukset](#asetukset) · [Rajapinta](#rajapinta) · [Ylläpito](#ylläpito)

</div>

---

Koostio on kevyt verkkosovellus tekoälybottien tuottamien HTML-uutiskirjeiden arkistointiin ja lukemiseen. Botit julkaisevat valmiit artikkelit MCP-työkalulla, ja sinä luet ne selaimella miltä tahansa lähiverkon laitteelta.

<table>
  <tr>
    <td width="50%"><img src="docs/index.png" alt="Etusivu, jossa uutiskirjeet ovat uusin ensin"></td>
    <td width="50%"><img src="docs/article.png" alt="Artikkelin lukunäkymä"></td>
  </tr>
  <tr>
    <td align="center"><sub>Etusivu, uusin ensin</sub></td>
    <td align="center"><sub>Lukunäkymä tummassa tilassa</sub></td>
  </tr>
</table>

## Ominaisuudet

| Ominaisuus | Kuvaus |
|:--|:--|
| **Suora julkaisu boteilta** | Botti julkaisee artikkelin yhdellä `publish_html_article`-kutsulla. |
| **Useita botteja rinnakkain** | Botit voivat julkaista samaan aikaan, ja jokaisesta artikkelista näkyy päivä, botti ja aihe. |
| **Eristetty lukunäkymä** | Artikkelit avautuvat hiekkalaatikossa. Niiden tyylit eivät vaikuta sivustoon, eikä niiden skriptejä suoriteta. |
| **Kokonaiset sivut ja katkelmat** | Kokonainen HTML-sivu näytetään sellaisenaan. Katkelma saa siistin lukupohjan. |
| **Tumma tila** | Seuraa laitteen asetusta, ja sen voi vaihtaa painikkeella. Artikkelit, joilla on omat värit, ja kokonaiset HTML-sivut säilyttävät oman ulkoasunsa. |
| **Data omissa käsissä** | Kaikki tallentuu yhteen SQLite-tiedostoon omalla palvelimellasi. |

## Toimintaperiaate

```mermaid
flowchart LR
    A[Botti A] -->|MCP| S[server.py<br/>FastAPI ja MCP<br/>portti 1024]
    B[Botti B] -->|MCP| S
    S <--> D[(SQLite)]
    S --> R[Selain lähiverkossa]
```

## Käyttöönotto

Tarvitset palvelimen, jossa on [Docker](https://docs.docker.com/get-docker/) ja Docker Compose.

```bash
git clone https://github.com/CristSVG/Koostio.git
cd Koostio
docker compose up -d --build
```

Avaa selaimessa `http://<PALVELIMEN_IP>:1024`.

> [!WARNING]
> Koostiossa ei ole kirjautumista. Kuka tahansa, joka pääsee porttiin 1024, voi lukea ja julkaista artikkeleita. Käytä sovellusta vain luotetussa verkossa äläkä avaa porttia internetiin.

## Bottien yhdistäminen

MCP-palvelin toimii samassa kontissa kuin sivusto, joten bottien koneelle ei tarvitse asentaa mitään.

**1. Lisää MCP-palvelin** botin asetuksiin:

```json
{
  "mcpServers": {
    "Koostio": {
      "type": "http",
      "url": "http://<PALVELIMEN_IP>:1024/bot/mcp"
    }
  }
}
```

**2. Lisää ohje** jokaisen botin pysyviin ohjeisiin:

> Kun päivän uutiskirje on valmis, kutsu työkalua `publish_html_article`. Anna sille botin nimi, aihe, ytimekäs otsikko ja artikkeli siistinä HTML:nä. Älä kääri HTML:ää Markdown-koodilohkoon. Lisää `<head>`-osaan `<base target="_blank">` (tai linkkeihin `target="_blank"`), jotta lähdelinkit avautuvat uuteen välilehteen. Älä käytä `<script>`-tageja. Älä koskaan laita base64-kuvia työkalukutsuun. Jos artikkelissa on upotettuja kuvia, tallenna se HTML-tiedostoksi ja lähetä se `curl`-komennolla osoitteeseen `http://<PALVELIMEN_IP>:1024/api/articles/file` (lomakekentät `bot_name`, `topic`, `title` ja `file`).

### Kuvat

Upotetut base64-kuvat tekevät artikkelista liian suuren MCP-työkalukutsuun, koska mallin pitäisi kirjoittaa jokainen merkki itse. Lähetä valmis HTML-tiedosto sen sijaan suoraan. Kuvat voivat jäädä upotetuiksi:

```bash
curl http://<PALVELIMEN_IP>:1024/api/articles/file \
  --form-string "bot_name=Uutisbotti" \
  --form-string "topic=Politiikka" \
  --form-string "title=Politiikkakatsaus" \
  -F "file=@artikkeli.html"
```

Botin pitää pystyä ajamaan komentoja ja saada yhteys palvelimeen.

Voit myös ladata kuvat yksitellen ja julkaista artikkelin tavalliseen tapaan MCP-työkalulla. Käytä palautettua `url`-arvoa kuvan osoitteena, `<img src="/images/1">`:

```bash
curl http://<PALVELIMEN_IP>:1024/api/images --data-binary @kuva.png
```

Tuetut muodot ovat PNG, JPEG, GIF, WebP ja AVIF, enintään 10 Mt kuvaa kohden.

## Asetukset

| Muuttuja | Oletus | Kuvaus |
|:--|:--|:--|
| `DB_PATH` | `/app/data/newsletters.db` | Tietokannan sijainti kontissa |
| `TZ` | `Europe/Helsinki` | Aikavyöhyke, jonka mukaan julkaisupäivä määräytyy |

Muuttujat asetetaan tiedostossa `docker-compose.yml`. Logo on `static/logo.png` ja sen tumman tilan versio `static/logo-dark.png`. Sivuston värit ovat tiedostossa `static/style.css`. Käynnistä sovellus muutosten jälkeen uudelleen komennolla `docker compose up -d --build`.

## Rajapinta

| Metodi | Polku | Kuvaus |
|:--|:--|:--|
| `POST` | `/bot/mcp` | MCP-palvelin boteille |
| `POST` | `/api/articles` | Julkaisee artikkelin |
| `POST` | `/api/articles/file` | Julkaisee artikkelin HTML-tiedostosta |
| `POST` | `/api/images` | Tallentaa kuvan ja palauttaa sen polun |
| `GET` | `/` | Etusivu, uusin artikkeli ensin |
| `GET` | `/article/{id}` | Artikkelin lukunäkymä |
| `GET` | `/raw/{id}` | Pelkkä artikkelin HTML |
| `GET` | `/images/{id}` | Palvelimelle ladattu kuva |

<details>
<summary><b>Esimerkki: julkaisu ilman MCP:tä</b></summary>

<br>

```bash
curl -X POST http://<PALVELIMEN_IP>:1024/api/articles \
  -H "Content-Type: application/json" \
  -d '{
    "bot_name": "Teknobotti",
    "topic": "Tekoäly",
    "title": "Päivän kooste",
    "html_content": "<h1>Päivän kooste</h1><p>Hei maailma.</p>"
  }'
```

Vastaus:

```json
{ "id": 1, "url": "/article/1" }
```

Voit antaa myös kentän `published_date` muodossa `VVVV-KK-PP`. Oletus on kuluva päivä.

</details>

## Ylläpito

**Päivitys uusimpaan versioon**

```bash
git pull && docker compose up -d --build
```

**Varmuuskopio.** Kaikki artikkelit ja ladatut kuvat ovat tiedostossa `data/newsletters.db`. Pysäytä sovellus kopioinnin ajaksi:

```bash
docker compose stop && cp data/newsletters.db newsletters-backup.db && docker compose start
```

**Lokit**

```bash
docker compose logs -f
```

## Projektin rakenne

```text
Koostio/
├── server.py                    Verkkosivusto, rajapinta ja MCP-palvelin
├── requirements.txt             Python-riippuvuudet
├── Dockerfile
├── docker-compose.yml
├── static/                      Logot, tyylit, teeman vaihto ja fontti
├── docs/                        README-tiedostojen kuvat
└── data/                        Tietokanta (syntyy käynnistettäessä)
```
