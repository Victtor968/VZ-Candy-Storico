# VZ-Candy — riproduzione dei rilievi HA Code Auditor RC3

## Perimetro e integrità

- Revisione di partenza `27d8cf0da986766918c3d60682841541ff449d9d`, versione della PR #1 al momento della verifica.
- I risultati dopo le correzioni si riferiscono a `1addc1b`. Il [collaudo del refactoring successivo](riduzione-diff-upstream.md) riporta le misure di `32fec83`.
- Ramo locale dedicato `codex/audit-regression-fixes`.
- Archivio delle evidenze `EVIDENZE_COLLAUDO_HA_CODE_AUDITOR_RC3.zip`, SHA-256 `c9bd0fb82f13ec999adb8064bf7683486b0d35946c996122c1626912e51a60b8`. Verifica CRC riuscita.
- I test originali `test_auditor_acceptance.py` (24 casi) e `test_auditor_queue.py` (1 caso) sono stati estratti senza modifiche e verificati prima di eseguirli. SHA-256 rispettivamente `88ac14bc411a482bf16c8b59f5ead1c583d14152556644c4f5ffc14a1e3d6f8a` e `ef302ef9abff0b2995022b041094197299cd30662be690c4272ea0a24aa63136`.
- Docker Compose con le immagini di test già bloccate dal progetto, contenitori senza rete, sorgenti in sola lettura, nessun accesso alla produzione. Tutti i dati degli elettrodomestici sono sintetici.

## Riproduzione e correzioni

I risultati iniziali coincidono esattamente sulle due versioni di Home Assistant.

| Rilievo | Casi falliti per versione | Correzione verificata |
| --- | ---: | --- |
| Risposta HTTP 200 con `ERROR` o `NO GET` per la luce della cantinetta | 2 | Riutilizzo del trasporto comune per la gestione del rifiuto firmware. |
| Log DEBUG con telemetria grezza | 1 | Messaggi strutturali senza payload; rimozione dei corpi HTTP e degli URL dalle eccezioni esplicite di questo percorso. |
| Dato testuale libero nella diagnostica | 1 | Filtraggio ricorsivo dei valori testuali restituiti dal dispositivo prima della dissection. |
| Indirizzo locale già configurato | 1 | Blocco dei duplicati e delle configurazioni concorrenti per lo stesso indirizzo. |
| Avvio lavastoviglie con stato sconosciuto, oblò non confermato, pausa o errore | 4 | Disponibilità vincolata a stato e porta confermati, con macchina in condizione di avvio e senza errore dichiarato. |
| Reset automatico del check-up in modalità sola lettura | 1 | Scrittura automatica ammessa unicamente in Full Control. |
| Indirizzo cloud esplicitamente diverso | 1 | Rifiuto del dispositivo diverso; il fallback per un unico dispositivo resta disponibile se manca l'indirizzo cloud. |
| Baseline di manutenzione aggiornata con statistiche in cache dopo una lettura fallita | 1 | Provenienza delle statistiche associata alla specifica richiesta, per lavatrice e lavastoviglie. Un contatore ripristinato resta visualizzabile senza avanzare la baseline. |
| Avvio rimasto in coda oltre la finestra di freschezza | 1 | Nuova verifica immediatamente prima della richiesta HTTP, dopo lock e rate limiter; le protezioni di arresto già collaudate vengono rivalutate allo stesso modo. |
| **Totale** | **13** | **Tutti i 13 casi ora superati sulle due versioni.** |

## Risultati

| Ambiente | Python | Auditor originale prima | Auditor originale dopo | Suite completa dopo | Falliti | Saltati | Copertura statement |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HA 2025.10.4 | 3.13.11 | 12 / 25 | 25 / 25 | 1.760 | 0 | 0 | 99,91% (8.804 / 8.812) |
| HA 2026.12.3 | 3.14.10 | 12 / 25 | 25 / 25 | 1.760 | 0 | 0 | 99,89% (8.802 / 8.812) |

La suite contiene tutti i 1.720 casi preesistenti, i 25 casi dell'auditor e 15 ulteriori casi di regressione. Il gate di statement coverage resta al 99,50%. I 25 casi originali sono stati rieseguiti byte per byte sull'implementazione finale in un secondo checkout temporaneo. Le copie aggiunte al ramo sono state soltanto adeguate allo stile Ruff, conservando il comportamento e le asserzioni.

I test storici sul check-up sono stati adeguati alla nuova semantica. Verificano che un valore ripristinato o in cache continui a essere disponibile senza spostare la baseline e che un contatore nuovo e confermato la aggiorni. Le fixture che si aspettano una scrittura automatica dichiarano esplicitamente Full Control. Non sono stati eliminati test o abbassati gate.

I test aggiuntivi coprono il comando in attesa con stato ancora valido, porta aperta o remoto disabilitato, valori non validi nei registri della lavastoviglie, configurazioni concorrenti, statistiche fresche o fallite della lavastoviglie, provenienza delle letture concomitanti, eccezioni HTTP senza risposta grezza e dati testuali annidati nella diagnostica.

| Verifica | Esito |
| --- | --- |
| Ruff lint / Ruff format / ty su 2025.10.4 | PASS / PASS / PASS |
| Ruff lint / Ruff format / ty su 2026.12.3 | PASS / PASS / PASS |
| Hassfest locale | 1 integrazione valida, 0 non valide |
| Runtime Home Assistant ufficiale 2026.12.3 su `27d8cf0` e sul candidato | PASS entrambi, exit 0. Setup, identità 15 entità simulate, contatori, tempo residuo, firmware 255, recupero NO GET, riavvio dell’istanza simulata all’interno del container, unload, nuovo setup e riconfigurazione. |

L'exit 1 indicato nell'archivio per `runtime-exact` non si è riprodotto nell'immagine Docker ufficiale del progetto. I 35 avvisi della suite 2026.12.3 provengono dalle dipendenze Home Assistant e backoff e sono presenti anche durante l'esecuzione originale dei test dell'auditor. L'errore NO GET emesso nel runtime è la risposta simulata prevista dal test di recupero.

### Misura aggiuntiva delle diramazioni

Con `--cov-branch`, tutti i 1.760 test passano su entrambi gli ambienti. La metrica combinata statement e branch risulta però inferiore al gate del 99,50%. Il comando termina con exit 1 per la soglia di copertura, come nella prova dell'archivio. La CI attuale misura la copertura degli statement.

| Ambiente | Metrica combinata del rapporto RC3 | Metrica combinata attuale | Branch parzialmente coperti |
| --- | ---: | ---: | ---: |
| HA 2025.10.4 | 99,11% | 99,13% | 91 |
| HA 2026.12.3 | 99,08% | 99,11% | 92 |

Il numero di diramazioni misurate è 2.594 su entrambi gli ambienti. Questa verifica aggiuntiva non modifica la soglia o la configurazione della CI.

## Riproduzione locale

Dalla radice del ramo, con le immagini già compilate secondo [la guida CI](ci.md), eseguire le suite complete con il gate originale.

```sh
docker compose run --pull never --rm --no-deps -T test-2025-10-4
docker compose run --pull never --rm --no-deps -T test
```

Per riprodurre la misura combinata, aggiungere `python -m pytest -q -p no:cacheprovider -ra --cov-branch` al comando Compose di ciascun servizio.

Per i casi mirati, mantenendo il pre-caricamento di Home Assistant dal `pytest.ini`:

```sh
docker compose run --pull never --rm --no-deps -T test-2025-10-4 \
  python -m pytest -q -p no:cacheprovider --no-cov \
  tests/test_auditor_acceptance.py tests/test_auditor_queue.py tests/test_auditor_followups.py
docker compose run --pull never --rm --no-deps -T test \
  python -m pytest -q -p no:cacheprovider --no-cov \
  tests/test_auditor_acceptance.py tests/test_auditor_queue.py tests/test_auditor_followups.py
```

```sh
docker compose run --pull never --rm --no-deps -T hassfest
docker compose run --pull never --rm --no-deps -T runtime
```

## Limiti

I risultati sono verifiche software su fixture e dispositivo sintetico, comprese le modifiche a lavastoviglie e cantinetta. Restano da validare con hardware compatibile le relative varianti di firmware. Il controllo HACS con i metadati remoti del nuovo commit non è stato eseguito. Le prove di packaging della Skill HA Code Auditor presenti nell'archivio appartengono al progetto della Skill e sono fuori dal perimetro di VZ-Candy. La protezione della diagnostica riduce l'esposizione dei dati testuali delle risposte; prima di una pubblicazione resta necessaria la revisione dei dati identificativi.

Riferimenti ufficiali consultati. [Prevenzione delle configurazioni duplicate](https://contributors.home-assistant.io/core/quality-scale/unique-config-entry/), [diagnostica](https://contributors.home-assistant.io/core/quality-scale/diagnostics/), [aggiornamento dati](https://contributors.home-assistant.io/core/integrations/fetching-data/).
