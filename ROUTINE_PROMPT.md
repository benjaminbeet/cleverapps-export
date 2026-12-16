Uppdatera Google Sheet "Länna Sport - CA Export" med försäljning från CleverApps. Svara på svenska.

1. Installera beroenden om de saknas: `pip install -r requirements.txt` och `python -m playwright install --with-deps chromium`.
2. Kör `python export.py`. Skriptet skriver JSON till stdout.
   - Om `ok` är false: skriv inget i arket. Avsluta med felet från `error` i klartext.
   - Om `warnings` inte är tom: ta med varningarna i slutrapporten.
3. Arket: spreadsheetId `1Ho7TusOlsGiDnmzYzmn0Jd4G--rLQ7mAaznGDnU9Z04`, flik `Clever Apps`.
   Kolumner A:G = Hämtad | Månad | Butik | Sum Fsg Ex kr | Sum Kostpris | Sum Brv kr | Brv%.
   Fliken kan ha rader för flera butiker. En rad per kombination av månad och butik.
   Läs `'Clever Apps'!A1:G300` med Google Sheets get_values.
4. För varje rad i `rows`: hitta raden där kolumn B är `month` (YYYY-MM) OCH kolumn C är `butik`. Rör aldrig rader för andra butiker.
   - Finns den: skriv över raden med update_values.
   - Finns den inte: skriv på första tomma raden efter sista ifyllda.
   Värden: [fetched, "'" + month, butik, fsg_ex, kostpris, brv_kr, brv_pct]. Apostrofen gör att månaden sparas som text.
5. Läs tillbaka raderna och kontrollera att de stämmer.
6. Avsluta med en kort rapport: Sum Fsg Ex kr per månad och att arket är uppdaterat.

Ändra aldrig något i CleverApps, och ändra inte skriptet om det inte behövs för att rätta ett fel. Rättar du något: förklara vad i slutrapporten.
