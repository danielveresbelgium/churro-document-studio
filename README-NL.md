# Churro Document Studio 0.4.2

[English](README.md) · [Versie 0.4.2](docs/release-0.4.2.md)

Lees een scan en de transcriptie naast elkaar. Verdeel een register in stroken, vergelijk de oorspronkelijke XML met correcties en koppel twijfelachtige lezingen aan het bronbeeld. Studio is een onafhankelijk communityproject voor [Churro OCR](https://github.com/stanford-oval/Churro). Het is geen officieel product van Stanford University of de Churro-ontwikkelaars.

![Tabelcontrole in Studio met een fictieve voorraadlijst](assets/studio.png)

**Controleer AI-transcripties zelf.** Een juist gelezen naam kan in de verkeerde rij staan. Controleer datums, namen en familierelaties op het origineel voordat je gegevens overneemt.

## Documentrestauratie

**Documentrestauratie gebeurt volledig lokaal op de CPU, zonder generatieve AI.** De filters reconstrueren geen ontbrekende letters.

Open een scan of pagina en kies **Documentrestauratie → Openen / opnieuw bewerken**. De originele pagina staat links. Kies een profiel, bekijk de maskers en vergelijk met de schuiflijn. Kies **Gebied selecteren** om alleen binnen een rechthoek te werken. Met **Beschermen** behoud je de bronpixels. **Als vlek markeren** kan ook inkt verwijderen. Controleer twijfelgevallen en fijne letters op hoge vergroting.

**Gebruiken voor OCR** accepteert de getoonde bewerking voor deze pagina. **Terug zonder wijzigingen** behoudt de vorige toestand. In het menu kun je wisselen tussen origineel en restauratie, opnieuw bewerken, verwerpen of apart exporteren. Kies een nieuwe PNG- of TIFF-naam. Laat JSON aangevinkt voor de herkomstgegevens. [Uitgebreide bediening en technische grenzen](docs/restauratie.md).

De titel vermeldt de actieve OCR-bron. Bestaande uitsneden, beeldcorrecties en rotatie blijven afzonderlijk gelden voor beide versies. Controleer de selectie of segmenten en start OCR zoals gewoonlijk. De statusbalk toont de bron van de geselecteerde transcriptie. Een waarschuwing betekent dat de actieve versie afwijkt. Een nieuwe OCR-opdracht voegt een transcriptie toe. Bewaar het project en het bronbestand samen. Gebruik versie 0.4.0 of hoger voor restauratieprojecten.

## Installatie op Windows 11

Installeer [uv](https://docs.astral.sh/uv/getting-started/installation/) en open PowerShell in de uitgepakte of gekloonde projectmap. Gebruik een nieuwe map met schrijfrechten.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

Het script haalt zo nodig Python 3.13.13 op en installeert Studio en de vastgelegde GUI-pakketten in `.venv`. Laat de bronmap op haar plaats. De opdracht `.venv\Scripts\churro-document-studio.exe` start dezelfde interface. Na verplaatsing installeer je opnieuw in een verse map.

## Churro Document Studio bijwerken

Dubbelklik op **update.bat** in de installatiemap. Het venster toont de geïnstalleerde versie, de nieuwste stabiele versie en bij een update de beschikbare release notes. Bevestig met **J** of **Y**. Druk op Enter om af te zien van de update. Sluit Studio als daarom wordt gevraagd. Laat het venster open tot het resultaat verschijnt.

**Vanaf 0.4.0 of ouder** download je eenmalig de officiële [Windows-zip](https://github.com/danielveresbelgium/churro-document-studio/releases/latest). Kopieer alleen `update.bat` en `scripts/update.py` naar dezelfde plaatsen in je bestaande installatie. Start daarna **update.bat**. Gebruik voor een eerste installatie de opdrachten hierboven.

De updater gebruikt de geïnstalleerde Python 3.13 en uv. Internet en schrijfrechten in de installatiemap volstaan. Git, een GitHub-account en administratorrechten zijn niet nodig. Het script controleert de SHA-256 van het Windows-pakket en bewaart de te wijzigen programmabestanden en pakketgegevens in `.studio-backups`. Lokale wijzigingen aan programmabestanden kunnen worden vervangen. Als afhankelijkheden veranderen, krijgen ook de pakketten en scripts van de desktopomgeving een back-up. Bij een installatie- of controlefout volgt automatisch herstel. Onderbreek de installatie niet en zet de computer niet uit tijdens deze stap.

Projecten, instellingen, modellen, de modelcache en de aparte Churro-omgeving blijven behouden. De updater verstuurt geen documenten, instellingen of lokale paden naar GitHub. Probeer het later opnieuw bij een tijdelijke aanvraaglimiet of als het pakket of de controlesom nog ontbreekt.

## Churro OCR instellen

1. Installeer voor OCR de [officiële Churro-backend](https://stanford-oval.github.io/Churro/) apart met de Hugging Face-provider en een geschikte CUDA-versie van PyTorch. Zorg zelf voor een lokale kopie van [churro-3B](https://huggingface.co/stanford-oval/churro-3B). Studio downloadt geen gewichten.
2. Zonder opgeslagen taalvoorkeur start Studio in het Engels. Kies bij de eerste start in **View → Settings** voor NL. De taal verandert direct. Studio onthoudt je keuze. Automatisch zoeken controleert `CHURRO_HOME`, Churro-mappen in de thuismap en op schijfstations en actieve omgevingen. Controleer de gevonden paden. Kies zo nodig eerst de installatiemap, daarna de vertrouwde `python.exe` waarin Churro is geïnstalleerd.
3. Kies de HF-cachemap die de submap `hub` bevat. Laat Modelmap leeg voor de [geteste revisie](docs/architecture.md) of selecteer een volledige lokale modelmap met configuratie, processor en gewichten.
4. Klik op **Verbinding testen** voor versies, GPU en modelcontrole. Klik op OK en kies **Churro OCR → Model laden** om de gewichten echt te laden. Controleer bij problemen het technische log en het vrije videogeheugen.
5. Zonder backend kun je de instellingen annuleren en lokaal bewerken. Open `examples/inventory.png` en voeg via Ctrl+I `examples/inventory.xml` toe. De screenshots tonen dit synthetische voorbeeld.

![Automatische stroken en voorbeeldweergave](assets/segments.png)

## Documenten vergelijken

1. Open een JPG, PNG, TIFF, WebP of PDF met Ctrl+O of sleep het naar het venster. Navigeer met het paginanummer. Een dubbele scan blijft één beeld. Gebruik Ctrl+I om een bestaande UTF-8 TXT/XML toe te voegen. Open je eerst tekst, kies dan Bestand → Afbeelding koppelen.
2. Zoom met het wiel, verschuif met de muis en kies Breedte, Pagina of 1:1. De draaiknop roteert 90°. F11 schakelt volledig scherm in. Onder Beeld staan Beeldinstellingen en Instellingen. Een taalwijziging werkt onmiddellijk.
3. Kies Selectie en trek met de kruiscursor een rechthoek. Buiten OCR annuleert Esc het tekenen en activeert het de handcursor. Kies verticaal of horizontaal splitsen en versleep de lijn. Beeld → Splitsing centreren herstelt de verticale middellijn. Ctrl+Spatie toont de uitsnede of beide delen achter elkaar. Beeld → Opgeslagen uitsnede herstelt een eerdere keuze.
4. Kies in Churro OCR de pagina, één kant, de selectie, beide delen of alle pagina’s. Esc stopt de lopende taak. Elk resultaat staat apart in de keuzelijst rechts. Beide delen worden links-rechts of boven-onder verwerkt. De GPU-meter toont het totale kaartgebruik. Ontlaad bij geheugentekort andere modellen.

## Controleren en opslaan

- Kies op het tabblad Tabel de juiste tabel. Dubbelklik om te wijzigen. Het menu Tabel biedt rij- en kolombewerkingen. Voor verplaatsen klik je eerst op het doel en daarna met Ctrl op de bron. Schrijf herhalingstekens zelf uit. Gebruik [?] en […] als markering. Structurele bewerkingen wissen rijcontroles van de betrokken tabel en maken koppelingen los van hun celnummer. Fragment en regio blijven bewaard.
- Kies de rijstatus boven de tabel en de documentstatus onder Informatie. Selecteer een beeldgebied en een cel of tekstfragment en klik Koppelen. Kies de koppeling rechtsboven om terug te navigeren. Controleer koppelingen na tekstwijzigingen, vooral bij herhaalde tekst.
- De bron blijft alleen-lezen. Tabelbewerkingen veranderen de gecorrigeerde XML. Pas handmatige XML-wijzigingen toe met de knop onderaan. Bewerk complexe cellen rechtstreeks in XML. Een handmatig gewijzigde leestekst staat los van de tabel. Via Bewerken kun je deze opnieuw uit XML opbouwen. Ctrl+F zoekt of vervangt, Ctrl+Z en Ctrl+Y werken binnen de actuele bewerking.
- Ctrl+S bewaart een JSON-project in Projects of elders. Laat het origineel op zijn plaats. Studio controleert de SHA-256 bij heropenen. Na een onderbreking biedt Studio herstel uit Projects/recovery.json aan.
- Ctrl+E exporteert het actieve resultaat. TXT en HTML gebruiken de leestekst, XML gebruikt de XML-versie en JSON bevat beide. CSV exporteert één geselecteerde tabel met een extra verificatiekolom. Excel gebruikt puntkomma’s en UTF-8 met BOM. Kies expliciet de oorspronkelijke of gecorrigeerde versie. Bij ongeldige XML blijft de bron beschikbaar. XML-export vereist goedgevormde XML.

## Een pagina aanpassen tijdens het lezen

Open **Beeld → Beeldinstellingen**. Verschuif de regelaars of typ een waarde voor **Helderheid** en **Contrast** (−100 tot +100) of **Scherpte** (0 tot 100). Probeer **Vervaagde inkt**, **Hoog contrast** of **Licht verscherpen** en pas daarna de waarden aan. Begin met weinig verscherping om de papierstructuur niet te benadrukken.

Het **Livevoorbeeld** behoudt je zoomniveau en positie. Schakel **Voor / Na** in en uit om te vergelijken met de pagina bij het openen van het venster. **Origineel** en **Instellingen herstellen** zetten de drie waarden op nul. Rechtzetten en bijsnijden blijven behouden. **Annuleren** verwerpt de wijzigingen.

Het voorbeeld is maximaal 1.500 pixels aan de langste zijde. **Toepassen** berekent het resultaat op volle werkresolutie vanuit de bron met de huidige paginageometrie. Controleer fijne lijnen op 1:1. OCR, segmentatie en PNG-export gebruiken het resultaat. Via Afbeelding kun je de bewerking ongedaan maken en opnieuw uitvoeren. Sla het project op om de instellingen per pagina te bewaren. Open zulke projecten met Studio 0.3.0 of hoger.

## Een pagina rechtzetten en bijsnijden

Gebruik **Afbeelding** of de werkbalk. Bewerkingen gelden per pagina. De scan en de SHA-256-hash blijven ongewijzigd.

- **Automatisch rechtzetten** stelt een hoek voor op basis van horizontale en verticale inktpatronen. Controleer het voorbeeld met het hulpraster, vooral bij gebogen pagina’s of vaag handschrift. Pas na **Toepassen** verandert de werkversie.
- **Handmatig rechtzetten** werkt van −45° tot +45° in stappen van 0,1°. Een positieve hoek draait tegen de klok in. Bij **Rechtzetten met lijn** trek je een lange lijn over een tabelrand of tekstregel. Studio kiest de dichtstbijzijnde horizontale of verticale as. Met **Herstellen** begin je opnieuw. **Annuleren** sluit zonder wijzigingen.
- **Bijsnijden** opent een aparte viewer. Trek een kader, versleep de binnenkant of gebruik de acht grepen. De donkere buitenrand valt weg. Zoom met het muiswiel en kies **Passend** voor het overzicht. **Randen zoeken** doet een voorstel bij egale zwarte of witte randen. Controleer kanttekeningen vóór **Bijsnijden toepassen**. **Selectie** beperkt alleen het OCR-gebied.
- Via **Afbeelding** kun je beeldbewerkingen ongedaan maken, opnieuw uitvoeren of de afbeelding herstellen. Sla het project op om de bewerkingen en geschiedenis per pagina te bewaren. **Bewerkte afbeelding exporteren** maakt een nieuw PNG-bestand op volle resolutie, inclusief de actuele helderheid, het contrast, de scherpte en de weergaverotatie.

Studio berekent gecombineerde rotaties rechtstreeks vanuit de bron en vergroot het canvas. Kadercoördinaten zijn pixelgrenzen op de voorgaande werkversie, in de volgorde links, boven, rechts, onder. Transcripties behouden hun oorspronkelijke beeldversie. Een ⚠ markeert resultaten, koppelingen en opgeslagen regio’s die controle vragen. Na rotatie omvat de rechthoek het gedraaide gebied en volgt de splitsing het omgerekende middelpunt van de lijn. Weggesneden gebieden worden mogelijk pas weer zichtbaar na ongedaan maken. Controleer de ligging vóór nieuwe OCR.

## Segmenten transcriberen · Ctrl+G

Kies in Churro OCR of op de werkbalk **Segmenten transcriberen**. Kies de volledige scan, links, rechts, een vooraf getekende selectie of beide pagina’s. Stel de boekvouw in met Vouw x. Kies 2–30 stroken per deel, standaard 5. Witruimte zoeken gebruikt lokale verschillen in helderheid. Gelijkmatig geeft vaste hoogtes. Wijzig deze basisinstellingen vóór handmatige correcties, want ze berekenen de grenzen opnieuw.

Controleer links en rechts afzonderlijk in de keuzelijst. Sleep de oranje lijnen tussen regels of stel de ondergrens in pixels in. Klik elk nummer aan voor een voorbeeld. Splits een strook of verwijder een grens. Vink ongewenste stroken uit. Schuine regels en lange halen kunnen een rechte grens kruisen. Alle grenzen gelden op de ongedraaide bron. De rotatie wordt op elke werkkopie toegepast.

Start na controle. Studio verwerkt links van boven naar beneden en vervolgens rechts. Pauzeren werkt vanaf de volgende strook. Esc onderbreekt de actieve OCR. Elk afgerond resultaat gaat direct naar het project en de herstelkopie. Sla op met Ctrl+S. Bij één opdracht beweegt de balk omdat het uiteindelijke aantal tokens onbekend is. Bij meerdere segmenten toont hij het aandeel voltooide segmenten. Alleen een geslaagde opdracht bereikt 100%. Hervatten gaat verder met het volgende segment. De tijdschatting start na twee resultaten. XML / Log toont de live generatie en technische meldingen. De tokensnelheid meet de generatie vanaf het eerste token. Het GPU-percentage en kaartgeheugen gelden voor de hele GPU.

Model laden en Model ontladen staan onder Churro OCR. Geladen houden houdt het model ook na de opdracht beschikbaar. Schakel dit uit om het geheugen na de reeks vrij te geven. Bij afsluiten stopt het achtergrondproces.

## Segmentresultaten · Ctrl+Shift+G

Kies de reeks en vink de versies aan die je samen wilt exporteren. Opnieuw voegt een aparte versie toe. Controleer bij herhaling welke versie is aangevinkt. Openen brengt je naar de uitsnede en de bewerkbare transcriptie. Onder Informatie staat de segmentstatus boven de documentstatus.

H-blokken delen exact dezelfde expliciete, unieke kolomkoppen. Tabellen zonder bevestigde structuur blijven afzonderlijke blokken. Bij Kolommen toewijzen combineert hetzelfde doelnummer meerdere bronkolommen in bronvolgorde. Gebruik bijvoorbeeld 2,3 en een letterlijk scheidingsteken om een cel te splitsen. Geef alle tabellen die je samen wilt plaatsen dezelfde doelstructuur. Handmatige M-blokken groeperen op doelbreedte. Controleer de uitlijning zelf. Ongelijke rijbreedtes corrigeer je eerst in de afzonderlijke tabel of XML.

CSV bevat blok, bronnummer, pagina, segment, tabel, rij, verificatie en signalen. JSON + XML bevat ook alle aangevinkte bronuitvoer en correcties. Signalen betreffen onder meer exact gelijke rijen, ontbrekende segmenten en ongelijke regelaantallen in cellen. Volledig weggevallen vermeldingen zijn hiermee niet altijd aantoonbaar. Geen enkele rij wordt automatisch verwijderd.

## Prestaties en grenzen

Op één testpagina van 2.016 × 1.792 pixels steeg de OCR-generatiesnelheid met geladen model van **15,65 naar 30,45 tokens per seconde (+94,6%)** op een NVIDIA RTX 5060 Ti met 16 GB VRAM. De CUDA Graphs-grens ging van 4.096 naar 8.192 contextposities. De XML bleef bytegelijk. De meting telt vanaf het eerste token. Het resultaat hangt af van document, hardware en software en is geen gegarandeerde winst.

Kies onder Beeld → Instellingen het OCR-profiel. Standard gebruikt de normale generatie. CUDA Graphs versnelt geschikte stappen met een vaste KV-cache en schakelt bij incompatibiliteit terug naar Standard. Na een afgebroken graph-worker probeert Studio het onvoltooide segment eenmaal opnieuw met Standard. Beide profielen vereisen CUDA, BF16 en minimaal 9 GiB vrij videogeheugen bij het laden.

Getest op Windows 11 met RTX 5060 Ti 16 GB, Python 3.13.13, Churro OCR 0.3.0, PyTorch 2.11.0+cu128, CUDA 12.8 en Transformers 5.27.1. Andere platforms, GPU-architecturen en versies zijn niet geverifieerd.

Op dezelfde zes regels bedroeg de eerdere gemiddelde snelheid 15,98 tegenover 42,09 tokens/s. Met CUDA Graphs lag de generatiesnelheid 163,4% hoger en daalde de verwerkingstijd met geladen model van 46,42 naar 18,21 seconden. Het piekgebruik van VRAM bleef vrijwel gelijk. Studio haalde toen 42,6 tokens/s met live XML en de hoogste gemeten PyTorch-allocatie in de reeks was 7.348 MiB. De [nieuwe metingen](docs/release-0.2.0.md) betreffen dezelfde uitsnede. De XML was bytegelijk. Dit voorspelt geen snelheid of juistheid op andere scans. Lange contexten gebruiken vanaf 8.192 posities weer de reguliere decoder.

## Privacy, licentie en bijdragen

OCR draait lokaal. Installatie vereist doorgaans internet. Instellingen, tijdelijke uitsneden en standaardprojecten staan onder `%LOCALAPPDATA%\ChurroDocumentStudio`. Projecten en JSON-export kunnen bronpaden, persoonsgegevens en originele tekst bevatten. Bewaar reservekopieën buiten Git. Kopieer bij migratie bestaande projecten naar de submap Projects en behoud hun bronbestanden.

Eigen Studio-code valt onder [MIT](LICENSE). Churro-code valt onder Apache 2.0. Voor de gewichten geldt de [Qwen Research License](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE) voor niet-commercieel onderzoek of evaluatie. Vraag voor commercieel gebruik een afzonderlijke licentie aan. Zie [rechten van derden](THIRD_PARTY_NOTICES.md), [bijdragen](CONTRIBUTING.md) en [beveiliging](SECURITY.md).
