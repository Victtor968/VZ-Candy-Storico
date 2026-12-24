# Riduzione delle modifiche condivise con upstream

## Perimetro

Refactoring locale di VZ-Candy a partire da `1addc1bcd647b61748572e98635f9478daac480c` (`codex/audit-regression-fixes`). Il riferimento upstream per il confronto è `f479b9339a498a2373494f97045b9f4b433a4d41`, già verificato nella precedente simulazione di integrazione. [Revisione upstream](https://github.com/bigmoby/home-assistant-candy/commit/f479b9339a498a2373494f97045b9f4b433a4d41). Il ramo `codex/reduce-upstream-diff` parte direttamente dal commit dell'audit e non include la precedente simulazione. Il commit del refactoring verificato è `32fec830ba3ee263cccbbb0f189ed55d272e931f`.

## Riduzione misurata

Per misurare il costo di integrazione sono stati conteggiati soltanto i file Python di `custom_components/candy` presenti anche nell'albero upstream. Un blocco diff è un hunk di `git diff --unified=0`; le righe cambiate sono la somma di inserimenti e rimozioni. I nuovi moduli del fork sono riportati separatamente.

| Metrica sui file Python condivisi | `1addc1b` | `32fec83` | Variazione |
| --- | ---: | ---: | ---: |
| File upstream modificati | 15 su 22 | 15 su 22 | invariati |
| Righe aggiunte | 1.060 | 705 | −355 (−33,5%) |
| Righe rimosse | 471 | 518 | +47 |
| **Righe modificate complessive** | **1.531** | **1.223** | **−308 (−20,1%)** |
| Blocchi diff | 248 | 224 | −24 (−9,7%) |

| File condiviso | Righe cambiate prima | Righe cambiate dopo |
| --- | ---: | ---: |
| `client/__init__.py` | 286 | 193 |
| `coordinator.py` | 192 | 120 |
| `diagnostics.py` | 73 | 12 |
| `button.py` | 196 | 161 |
| `helpers.py` | 106 | 77 |
| `__init__.py` | 300 | 290 |
| `sensor.py` | 204 | 196 |

La riduzione riguarda il codice condiviso. L'intero sorgente Python dell'integrazione aumenta di 148 righe nette rispetto a `1addc1b` perché viene suddiviso in sei moduli dedicati, con import espliciti, confini documentati e punti di ingresso compatibili. Il numero di file upstream modificati resta invariato; le correzioni effettive continuano a richiedere interventi nei loro punti di integrazione.

## Confini del nuovo codice

| Modulo del fork | Responsabilità |
| --- | --- |
| `remote_button.py` | Controlli di disponibilità e freschezza dei comandi, coda di trasporto, arresto, rifiuti e ripristino dello stato pending. |
| `statistics.py` | Coordinator delle statistiche confermate, recupero dei valori persistiti e unico aggiornamento della baseline check-up per lavatrice e lavastoviglie. |
| `telemetry.py` | Finestra temporale del NO GET, polling specifico del profilo e attributi di telemetria e affidabilità delle fasi. |
| `client/responses.py` | Eccezioni tipizzate, interpretazione dei rifiuti HTTP 200 e validazione della risposta di scrittura. |
| `client/washer_start_diagnostics.py` | Diagnostica temporanea del comando di avvio e primo valore DryT, senza payload completi o credenziali. |
| `diagnostics_privacy.py` | Oscuramento case-insensitive e ricorsivo dei dati testuali grezzi. |

I nomi pubblici delle classi e delle eccezioni restano disponibili nei moduli precedenti. In `helpers.py` è ripristinato il nome upstream `_device_info` e mantenuto l'alias `device_info_for` per i chiamanti del fork. La dichiarazione upstream dei campi privati della diagnostica è conservata con l'estensione delle chiavi aggiuntive in `diagnostics_privacy.py`. L'import storico `button.asyncio` resta disponibile per i test e gli eventuali chiamanti locali già esistenti, con una sola esenzione Ruff F401 limitata a quel re-export. Nessuna regola generale di lint, tipizzazione o copertura è stata modificata.

`model_profiles.py`, `client/model.py`, `config_flow.py`, `client/cloud.py`, i workflow, i lock delle dipendenze e il manifest rimangono identici a `1addc1b`. Nessuna dipendenza aggiuntiva. Nessun file di test è stato modificato, aggiunto o rimosso nel ramo del refactoring.

## Verifiche Docker

Ambienti e gate identici a quelli esistenti, connessione disabilitata e sorgenti montati in sola lettura. I dati e l'hardware sono simulati.

| Verifica | HA 2025.10.4 (Python 3.13.11) | HA 2026.12.3 (Python 3.14.10) |
| --- | ---: | ---: |
| Selezione mirata | 393 PASS | 393 PASS |
| Suite completa | **1.760 PASS, 0 FAIL, 0 SKIP** | **1.760 PASS, 0 FAIL, 0 SKIP** |
| Copertura statement prima | 99,91% (8.804 / 8.812) | 99,89% (8.802 / 8.812) |
| Copertura statement dopo | **99,91% (8.869 / 8.877)** | **99,89% (8.867 / 8.877)** |
| Casi originali dell'archivio HA Code Auditor RC3 | 25 PASS | 25 PASS |
| Ruff lint / format / ty | PASS / PASS / PASS | PASS / PASS / PASS |

I 25 casi originali sono stati rieseguiti in un checkout separato dopo verifica degli SHA-256 dei due file dell'archivio, senza modificarli. Il gate originale del 99,50% è attivo. I 35 avvisi nell'ambiente 2026.12.3 appartengono alle dipendenze e corrispondono al collaudo di riferimento.

- Hassfest locale ha validato una integrazione con zero integrazioni invalide.
- Il runtime ufficiale HA 2026.12.3 è terminato con exit 0. Setup, identità delle 15 entità simulate, contatori, tempo residuo 14→0, codice firmware 255, recupero NO GET, riavvio della sola istanza simulata, unload, nuovo setup e riconfigurazione sono stati verificati.
- La costruzione locale di prova dell'archivio di installazione ha confermato integrità ZIP e presenza di tutti e sei i nuovi moduli, byte per byte identici al commit. Nessun tag o release è stato creato.

## Ripetizione dell'aggiornamento upstream ipotetico

È stato riprodotto esattamente il precedente scenario sintetico `64acf6435250a80209e55f2ee36ae23df4b29854` in due worktree temporanei, prima su `1addc1b` e poi su `32fec83`. Lo scenario è intenzionalmente concentrato sui punti condivisi che richiedono le correzioni del fork. Non rappresenta una revisione nuova o reale del progetto padre.

| Metrica del merge | Prima | Dopo |
| --- | ---: | ---: |
| File in conflitto | 5 | 5 |
| Blocchi in conflitto | 6 | 6 |
| Righe lato fork nei blocchi in conflitto | 60 | 48 (−20%) |
| Righe lato aggiornamento ipotetico | 29 | 29 |
| Righe lato fork nel conflitto di `client/__init__.py` | 18 | 6 |

I cinque file in conflitto restano `__init__.py`, `client/__init__.py`, `client/model.py`, `config_flow.py` e `pytest.ini`. Sono punti di integrazione essenziali per garanzie di sicurezza, unità di misura e CI. La nuova normalizzazione ipotetica delle risposte di scrittura è stata integrata in `client/responses.py`, preservando integralmente il trasporto del refactoring. Nel worktree separato, il merge simulato `190ba5dd7d3b8bd0286d6e1e1f41a99e3c86bee1` ha quindi superato 1.778 test (nessun fallito o saltato), con copertura 99,91% e 99,89%. Questa revisione sperimentale resta distinta dal ramo del refactoring e non viene candidata alla produzione.

## Risultato e limiti

La riduzione delle righe condivise e del volume dei conflitti rende più delimitata la manutenzione del fork. Il numero di conflitti dello scenario intenzionalmente avverso rimane uguale perché le correzioni devono comunque integrarsi con il codice upstream. Rimane necessaria la revisione semantica dei futuri aggiornamenti reali. I risultati riguardano il software su fixture e dispositivo sintetico; non costituiscono un nuovo collaudo hardware. Il controllo HACS con i metadati remoti del commit locale non è stato eseguito.

## Riproduzione

Dalla radice del ramo locale con le immagini già compilate, usare il gate esistente:

```sh
docker compose run --pull never --rm --no-deps -T test-2025-10-4
docker compose run --pull never --rm --no-deps -T test
docker compose run --pull never --rm --no-deps -T hassfest
docker compose run --pull never --rm --no-deps -T runtime
```

Il confronto è riproducibile con `git diff --numstat f479b93..1addc1b` e `git diff --numstat f479b93..32fec83` limitati ai sorgenti Python presenti nell'albero di `f479b93`.
