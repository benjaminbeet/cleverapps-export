# CleverApps till Google Sheets

Hämtar varje dag försäljningen för **innevarande och föregående månad** ur CleverApps. Underlaget är rapporten *Daglig försäljning*, butik 99 E-Com, utan Arbetskläder, Klubb, Sport & träning och Övrigt. Siffrorna skrivs till fliken **Clever Apps** i arket *Länna Sport - CA Export*.

- `export.py` loggar in i CleverApps med en webbläsare utan skärm, sätter filtren och skriver summorna som JSON.
- `ROUTINE_PROMPT.md` är instruktionen till den schemalagda uppgiften i Claude Code. Uppgiften kör skriptet och för in resultatet i arket.

## Engångsinställning

### 1. GitHub
1. Skapa ett konto på github.com med **Continue with Google**.
2. Skapa ett nytt repo: **New repository**. Döp det till `cleverapps-export` och välj **Private**.
3. Klicka på **uploading an existing file** och dra in alla filer från den här mappen. Klicka sedan på **Commit changes**.

### 2. Miljö i Claude Code
Gå till claude.ai/code och koppla ditt GitHub-konto när du blir ombedd. Ge Claude tillgång till repot `cleverapps-export`. Skapa sedan en ny **miljö** i miljöväljaren:

- **Namn:** `CleverApps`
- **Network access:** Custom. Kryssa i att även standardlistan (Trusted) ska ingå, och lägg till de här domänerna, en per rad:
  ```
  lanna.cleverapps.se
  cdn.playwright.dev
  playwright.download.prss.microsoft.com
  playwright.azureedge.net
  ```
- **Environment variables:**
  ```
  CA_COMPANY=lanna
  CA_USER=<ditt användarnamn i CleverApps>
  CA_PASSWORD=<ditt lösenord i CleverApps>
  ```
  Värdena syns för alla som använder miljön. Dela den inte, och använd helst ett eget CleverApps-konto som bara kan läsa rapporter.
- **Setup script:**
  ```
  pip install playwright && python -m playwright install --with-deps chromium
  ```

### 3. Schemalagd uppgift
Gå till claude.ai/code/scheduled och klicka på **New scheduled task**. Fyll i:
- **Repo:** `cleverapps-export`
- **Miljö:** `CleverApps`
- **Kopplingar:** endast Google Sheets
- **Schema:** varje dag 07:43
- **Instruktion:** klistra in innehållet i `ROUTINE_PROMPT.md`

Kör uppgiften en gång direkt med **Run now** och kontrollera arket.

## Felsökning
- Kör `python export.py --months 202611 202612` för att hämta valfria månader.
- Om CleverApps byter namn på en kategori syns det som en varning i uppgiftens rapport.
- Lösenordet byts i miljöns variabler.
