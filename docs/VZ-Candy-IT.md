# VZ-Candy — Guida italiana

> **Stato del progetto: sviluppo e collaudo.** Il fork parte da [Candy Simply-Fi 1.8.0](https://github.com/bigmoby/home-assistant-candy/commit/f479b9339a498a2373494f97045b9f4b433a4d41), commit upstream `f479b93`. Per identificare una build del fork indica il commit. Il [verbale del 22–23 dicembre](collaudo-cbdo.md) documenta le prove più recenti sulla Candy e indica la revisione usata in ciascuna.

VZ-Candy è un fork indipendente di [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy), per Home Assistant. Conserva la licenza MIT e il dominio `candy`, così da mantenere la compatibilità con le configurazioni esistenti. Non è un prodotto ufficiale Candy, Hoover o Haier.

## 1. Obiettivi e compatibilità

Il fork nasce per mantenere sotto controllo le correzioni, verificare gli aggiornamenti prima dell'installazione e migliorare la gestione della lavasciuga tramite Home Assistant.

| Modello | Interfaccia | Stato del collaudo |
| --- | --- | --- |
| Candy CBDO485TWME/1-S | `3D_DUAL` | Avvio, residuo, fine ciclo, programmi aggiuntivi, arresto, un ciclo completo con asciugatura e programmazioni ritardate annullate. [Verbale per revisione](collaudo-cbdo.md) |
| Altri modelli Simply-Fi | Diverse | Compatibilità ereditata dall'originale; non ricollaudata integralmente nel fork |

Le prime prove hardware sono state eseguite su Home Assistant 2026.12.2. Le prove successive su 2026.12.3 sono riportate nel verbale. Non equivale a una certificazione di compatibilità con tutti i modelli, firmware o versioni di Home Assistant. Per altre famiglie fare riferimento alla [matrice originale](../README.md#compatibility-note).

### Correzioni introdotte nel fork

- Interpretazione di `RemTime` in minuti per la CBDO485TWME/1-S con interfaccia `3D_DUAL`. Per una lavasciuga già riconosciuta come tale, configurata in sola lettura e priva del modello, l'opzione di compatibilità è disponibile nella schermata «Contatori di manutenzione» se l'interfaccia è vuota o `3D_DUAL`. Puoi selezionarla durante la configurazione o nelle opzioni di una voce esistente. Applica la conversione della telemetria. Per i comandi serve il controllo completo.
- La disponibilità dei pulsanti di lavaggio richiede uno stato utilizzabile, il controllo remoto attivo e l'assenza di altri comandi in corso.
- Il coordinatore distingue una lettura riuscita da uno stato mantenuto in cache in seguito a timeout o errori. La cache non costituisce da sola un'autorizzazione all'invio di un comando.
- Ricontrollo della disponibilità nel percorso di invio dei comandi dei pulsanti. Queste modifiche non sostituiscono le protezioni fisiche dell'elettrodomestico e non attestano ogni possibile condizione interna.

- Il sensore principale di lavatrice e lavasciuga espone `last_successful_read` e `telemetry_confirmed`. I pulsanti remoti di lavatrici, lavasciuga, asciugatrici e lavastoviglie, eccetto Stop, richiedono una conferma entro 90 secondi. La stessa soglia vale per l'autodosaggio della lavatrice. Stop può usare l'ultimo stato remoto noto finché ha meno di sei minuti. Su lavatrici, lavasciuga e lavastoviglie può anche attendere la fine di una lettura delle statistiche. Con `NO GET` persistente, dopo il limite il polling rende lo stato indisponibile. [Protezioni per famiglia](remote-control.md#telemetry-and-command-failures).
- Polling di 20 secondi per il modello CBDO485TWME/1-S durante ciclo, pausa e partenza ritardata. L'intervallo ordinario è 60 secondi. Lo stato offline segue la logica di recupero.
- Lettura delle statistiche distinta dall'invio di un comando: il blocco viene rilasciato e i listener notificati anche in caso di errore. Non viene forzata una lettura supplementare: una lettura saltata o un errore invalidano la conferma, il polling normale la ripristina.
- Una lettura `NO GET` indica telemetria temporaneamente indisponibile. I pulsanti remoti traducono il rifiuto del comando e alcuni errori di connessione in un messaggio Home Assistant. Verifica lo stato fisico prima di ritentare.
- Costruzione di `DeviceInfo` tramite argomenti del costruttore, senza la sintassi da dizionario deprecata in HA 2026.12. Il timestamp della lettura reale è escluso dagli attributi registrati dal Recorder.

## 2. Installazione e aggiornamenti

### Prima di iniziare

- Verificare che l'elettrodomestico sia già connesso alla rete locale e raggiungibile da Home Assistant.
- Predisporre un backup della configurazione e dell'intera cartella `custom_components/candy`. Se si modifica anche Lovelace, salvare la relativa plancia.
- Eseguire i primi test in un ambiente separato; sul sistema reale installare solo revisioni esaminate e durante una fase di inattività dell'elettrodomestico.

### Installazione di sviluppo (manuale)

1. Scaricare il sorgente dal [repository VZ-Candy](https://github.com/Victtor968/VZ-Candy), selezionando il commit o il tag concordato, non un ramo aggiornabile senza controllo. In questa fase non esiste ancora una release stabile.
2. Nell’archivio dei sorgenti la cartella è `custom_components/candy`. Lo ZIP del pacchetto manuale contiene `candy/` alla radice. Sostituire l'intera cartella `custom_components/candy`, conservando la copia precedente fuori dalla directory delle integrazioni attive. Mantenere la voce Candy già configurata e verificare i file del commit. Usare una sola sorgente per il dominio `candy`.
3. Controllare la configurazione (su Home Assistant OS/Supervised, ad esempio `ha core check`). Se il controllo fallisce, ripristinare il backup prima di riavviare.
4. Riavviare Home Assistant e controllare il caricamento dell'integrazione, i log, le entità e la configurazione esistente.
5. Se l'integrazione non è già configurata, aggiungere **Candy** da Impostazioni → Dispositivi e servizi → Aggiungi integrazione; inserire l'IP locale dell'elettrodomestico e seguire il flusso di configurazione. Il controllo completo, se supportato, richiede il catalogo programmi e può comportare un'autenticazione iniziale Simply-Fi. Non inserire credenziali in file di configurazione pubblici.

### Marketplace (Home Assistant 2026.11 e successivi) / HACS (versioni precedenti)

Da Home Assistant 2026.11 il Marketplace prende in carico i repository
installati con HACS. Il fork può essere aggiunto come repository personalizzato.
Il nome del pacchetto in `hacs.json` è VZ-Candy. La voce integrata conserva il dominio
`candy`, il nome Candy e la versione manifest `1.8.0`. Identifica il fork
installato manualmente dal commit e controlla la sorgente degli aggiornamenti.
La migrazione automatica HACS→Marketplace conserva la sorgente esistente.
Il passaggio dall'originale al fork resta da validare. Se l'interfaccia
propone «Elimina e disinstalla», interrompi la prova prima di cancellare
la configurazione, i dispositivi e le entità. [Guida alla distribuzione](distribution.md#marketplace-and-hacs) · [Documentazione Home Assistant](https://www.home-assistant.io/integrations/marketplace/#coming-from-hacs)

### Polling nativo di Home Assistant

Verificare nelle opzioni di sistema della voce Candy che **Abilita il rilevamento delle variazioni** sia attivo. Se è disabilitato, la frequenza configurata nel coordinatore non basta: la plancia riceve aggiornamenti soltanto attraverso altre richieste. Una eventuale automazione di recupero deve interrogare lo stato solo se necessario, senza inviare comandi di lavaggio o usare l'assorbimento per simulare il residuo.

### Ripristino

Se si verificano errori, interrompere le modifiche, attendere che l'elettrodomestico sia inattivo, ripristinare la cartella precedente, verificare la configurazione e riavviare Home Assistant. Se necessario ripristinare anche la plancia dal backup. Verificare nuovamente disponibilità e log. Non rimuovere l'integrazione né l'archivio delle entità solo per eseguire un rollback del codice.

## 3. Utilizzo quotidiano

Il controllo remoto deve essere abilitato fisicamente dalla lavatrice, secondo le indicazioni del modello. Home Assistant non deve eludere il consenso locale, il blocco oblò o le altre protezioni del dispositivo.

1. Preparare il cestello, chiudere l'oblò e verificare acqua e alimentazione.
2. Selezionare il programma e i parametri disponibili: temperatura, centrifuga, ritardo e, dove supportata, asciugatura.
3. Per consultare i cicli supplementari, attivare **Programmi aggiuntivi** (denominazione originale: NFC). Il selettore dei programmi mostra le ricette associate a un programma base supportato. Non è necessario avvicinare il telefono per il comando Wi-Fi. La durata effettiva è restituita dalla lavatrice, non garantita dalla descrizione del catalogo.
4. Controllare che la telemetria sia recente e che il pulsante di avvio risulti disponibile. Confermare l'avvio solo dopo aver verificato il programma.
5. Durante il ciclo verificare lo stato, la fase e il tempo residuo. Le impostazioni non modificabili devono risultare indisponibili; il comando di arresto è proposto se consentito dalla macchina.
6. Attendere la conclusione effettiva del ciclo prima di preparare un nuovo lavaggio. Se il controllo remoto viene disattivato, riabilitarlo dal pannello quando necessario.

Il residuo è una stima generata dall'elettrodomestico, non un timer locale che diminuisce obbligatoriamente ogni 60 secondi. L'aggiornamento dipende dalla frequenza di interrogazione, dalle fasi del programma e dalla risposta del firmware. In caso di dati obsoleti aggiornare lo stato, senza ripetere alla cieca un comando già inviato.

Sulla CBDO485TWME/1-S, il selettore del ritardo prepara una programmazione.
Il firmware conferma il ritardo dopo l'invio. `DelVal=2` durante una partenza
programmata vale due ore. In attesa `DelVal=255` equivale a nessun ritardo
programmato. `Err=255` è un altro registro e il suo significato resta
sconosciuto. Home Assistant calcola l’orario dalla prima lettura valida con
ritardo positivo e lo mantiene durante l’attesa. Un ricaricamento
dell’integrazione può ricostruire la stima. Durante la programmazione
`RemTime` è la durata del ciclo stimata dal firmware. Dopo l'annullamento
il selettore può conservare il valore come anteprima, mentre il sensore
confermato torna a zero. [Prove con ritardo di due ore](collaudo-cbdo.md#partenza-ritardata-e-annullamento-dalla-plancia).

## 4. Plancia Home Assistant

La plancia utilizzata nel collaudo è una configurazione Lovelace separata dall'integrazione, con:

- stato, fase, minuti residui e parametri impostati;
- disponibilità di avvio/arresto, controllo remoto e indicazione di dato HA non recente;
- selettori e opzioni native compatibili con il programma;
- pulsanti condizionali con conferma esplicita;
- aggiornamento manuale dello stato e monitoraggio di recupero opzionale;
- assorbimento e consumi rilevati da una presa con misurazione elettrica indipendente.

I sensori di potenza e gli identificativi delle entità sono specifici dell'installazione, non fanno parte del pacchetto Candy. I template della plancia personalizzata non sono ancora distribuiti con il fork. Si possono utilizzare come punto di partenza gli [esempi originali](../dashboard/README.md), adattandoli alle entità effettive e alla lingua. Non confondere l'ora di aggiornamento dell'entità HA con una prova autonoma di comunicazione riuscita.

## 5. Diagnostica e segnalazioni

- Se il comando non è disponibile: verificare alimentazione, rete, posizione del selettore, controllo remoto e aggiornamento dello stato.
- Se il tempo residuo è anomalo: annotare modello, tipo interfaccia, firmware (se disponibile), programma, valore mostrato sul display e valore HA alla stessa ora.
- Consultare i log di Home Assistant prima di reinstallare. Se la voce Candy è già configurata, usare «Scarica diagnostica» dal menu della voce. Prima di allegare il file a una segnalazione pubblica, rileggerlo ed eliminare eventuali dati identificativi.
- Non pubblicare IP o MAC privati, seriali, credenziali, chiavi di cifratura, token, configurazioni complete o log non verificati. Non esporre l'API locale dell'elettrodomestico a Internet.
- Segnalare problemi specifici del fork su [GitHub](https://github.com/Victtor968/VZ-Candy/issues), se la funzione Issues è abilitata. Allegare solo dati necessari e anonimizzati.


Per diagnosticare un singolo avvio della lavatrice, impostare a `debug` il solo logger
`custom_components.candy.washer_start`. Due righe con lo stesso `id` associano
il programma, i campi di asciugatura presenti nella richiesta e l'esito della
scrittura al primo `DryT`. Nel [ciclo combinato verificato sulla CBDO485TWME/1-S](collaudo-cbdo.md#ciclo-completo-con-pronto-stiro)
l'integrazione invia l'obiettivo di asciugatura nel campo `Dry`. Il valore di
stato `DryT` proviene dalle successive letture della lavatrice.
`http_200_without_rejection` indica
che la richiesta HTTP è riuscita e che il client non ha riconosciuto un rifiuto
esplicito. `first_DryT=0` indica che la Candy ha riportato un valore zero.

L'osservazione usa le letture di stato già previste e si ferma dopo il primo
`DryT` o dopo 120 secondi. Se non arriva alcun `DryT`, il successivo stato
dopo la scadenza o un nuovo avvio chiude la traccia con `not_observed`. Il
logger dedicato omette indirizzi, comandi completi, credenziali e corpo delle
risposte.

## 6. Collaudo prima della prima release

Questa sezione conserva le prove precedenti. Il [verbale del 22–23 dicembre](collaudo-cbdo.md)
riporta il ciclo combinato completo, l'orario di partenza, le programmazioni
annullate e la verifica di installazione di `125d47f`.

| Prova | Esito |
| --- | --- |
| Integrità dei file, backup, controllo configurazione e riavvio HA della build e88c73b | Superata |
| Conversione unità del residuo e selezione del modello | Superata in test isolati |
| Protezioni dei comandi su telemetria obsoleta | Superate in test isolati e osservate in HA |
| Primo Rapid 14: avvio e confronto con display (12 min) | Avvio superato; ritardo a fine ciclo rilevato |
| Secondo Rapid 14: 30 °C, 800 giri/min, senza asciugatura | Avvio e fine automatica superati |
| Polling automatico durante il ciclo e residuo decrescente senza refresh manuale | Superato sul secondo ciclo |
| Fine ciclo `Finished`, fase Fine, residuo 0 min | Superata (con transizione automatica) |
| Notifica di fine ciclo | Invio registrato da Home Assistant. Ricezione sull’iPhone confermata dall’utente nelle prove successive Rapid 14 e Scarico e Centrifuga. |
| Selezione e avvio programma aggiuntivo Sport – Costumi e Bikini | Superato al secondo tentativo; primo tentativo fallito prima della connessione HTTP |
| Arresto del programma aggiuntivo durante il risciacquo | Superato; stato Idle, fase Arrestato, comandi aggiornati e assorbimento in standby |
| Regressioni su polling, timeout, statistiche, pulsanti e DeviceInfo | Superate. [Comandi di riproduzione in Docker](#regressioni-riproducibili-in-docker). |
| Suite GitHub Actions (commit `5aea7bf`, run 16) | Superata: pytest (1601 casi raccolti), Ruff lint e formato, ty, Hassfest |
| Installazione candidato `5aea7bf` e controllo configurazione | Integrità dei file verificata; `ha core check` superato |
| Riavvio Home Assistant con `5aea7bf` | Lettura reale ripresa automaticamente e comandi abilitati solo dopo la lettura delle statistiche; osservata nuova risposta firmware `ERROR` |
| Test reale di perdita e ripristino comunicazione | Superato sul candidato 2694942; dettagli sotto |
| Installazione Marketplace e migrazione da repository con dominio candy | Da collaudare in ambiente isolato; conflitto del dominio confermato sul sistema reale |

**Diagnosi della prova iniziale:** la preferenza di sistema HA `pref_disable_polling` era attiva (polling disabilitato); l'automazione locale interrogava il dispositivo ogni tre minuti. Il polling nativo è ora riabilitato; il monitor esterno interviene solo quando il ciclo/assorbimento indica attività e la lettura manca da almeno 45 secondi. Nel secondo Rapid 14 sono state osservate letture reali circa ogni 20–22 secondi, anche con residuo invariato. Il passaggio automatico a `Finished`, il residuo 0 e la fase Fine sono stati osservati in plancia.

**Programmi aggiuntivi e arresto:** l'interruttore espone le ricette riconosciute dal catalogo senza avviare alcun ciclo autonomamente. Il programma Sport – Costumi e Bikini, descritto come breve, ha restituito un tempo iniziale di 49 minuti, 30 °C e 900 giri/min. Il primo invio ha prodotto un errore di connessione TCP; dopo una nuova lettura confermata il secondo avvio è riuscito. L'arresto durante il risciacquo, con 18 minuti residui, è stato confermato dal passaggio a Idle e dalla riduzione dell'assorbimento fino allo standby. Non è stata verificata la conclusione naturale di quel programma supplementare.

**Controlli e limiti:** la risposta di risveglio `NO GET` è ora gestita senza inventare uno stato. Il codice di errore 255 osservato una volta e la ricetta `NEW_CLOTHES` non associata a un programma base restano da documentare sul firmware: non sono rimappati né dichiarati innocui senza riscontro. La centrifuga fisica è stata osservata mentre l'indicatore di fase riportava ancora Lavaggio; il significato dei valori di fase deve essere verificato ulteriormente, senza introdurre deduzioni arbitrarie. Si mantiene la compatibilità ereditata con gli altri modelli, senza affermare test fisici su di essi.

**CI sul fork:** GitHub Actions è stata abilitata per il ramo `develop`, usando runner standard del repository pubblico, con permessi di lettura e senza caricamenti Codecov. Hassfest e il controllo dei tipi hanno superato il run 4. Pytest ha raccolto 1599 test e rilevato 8 test non superati: 5 contatori di manutenzione e 3 confronti degli attributi di telemetria del sensore. Sono state introdotte una lettura delle statistiche condivisa tra richieste concorrenti e prove esplicite sugli attributi aggiunti; non sono stati rimossi i controlli preesistenti. Ruff ha segnalato anche import e formattazione. Sono stati aggiunti test di recupero basati sulle interrogazioni pianificate, non solo su refresh forzato. Nel run 8 non risultano più segnalazioni sulle prove dei sensori o del recupero programmato, ma restano sette anomalie sui contatori. L'aggiornamento dei contatori di manutenzione è stato separato dal reset in background e attende la conclusione della lettura, mantenendo i test originali di manutenzione e pianificazione. Il [run 16](https://github.com/Victtor968/VZ-Candy/actions/runs/50816333902) sul commit `5aea7bf` ha concluso con successo i controlli Ruff, Ruff Format, ty, pytest (1601 casi raccolti) e Hassfest. Il collaudo hardware successivo ha rilevato una nuova anomalia: dopo il riavvio l'endpoint delle statistiche ha restituito `{"response":"ERROR"}` senza `statusCounters`. La build in sviluppo tratta esclusivamente queste risposte esplicite (`ERROR` o `NO GET`) come errore di lettura recuperabile entro i limiti esistenti, preservando i contatori precedenti e bloccando le scritture fino alla successiva telemetria confermata. Sono stati aggiunti test di regressione per l'errore singolo seguito da risposta valida e per l'errore persistente con dati precedenti. Il [run 18](https://github.com/Victtor968/VZ-Candy/actions/runs/50819029068) ha superato pytest (1603 casi raccolti), Ruff lint, ty e Hassfest; la sola segnalazione del formatter è stata corretta senza alterare i test. Il [run 19](https://github.com/Victtor968/VZ-Candy/actions/runs/50819910116), commit `2694942`, ha superato Ruff lint, Ruff Format, ty, pytest e Hassfest. Il collaudo fisico del candidato aggiornato resta un criterio di rilascio: la perdita del collegamento del browser a Home Assistant non è una dimostrazione di perdita della comunicazione tra Home Assistant e lavatrice. Nessun tag è stato pubblicato.

### Regressioni riproducibili in Docker

Esegui i tre gruppi dalla radice del repository. `test-2025-10-4` usa Home
Assistant 2025.10.4 e `test` usa Home Assistant 2026.12.3. I comandi selezionano
i casi della suite attuale.

```sh
docker compose build test-2025-10-4 test

for service in test-2025-10-4 test; do
  # Polling, timeout, comandi e registro dispositivi
  docker compose run --rm --no-deps -T "$service" python -m pytest --no-cov -p no:cacheprovider \
    tests/test_coordinator_resilience.py tests/test_command_invariants.py \
    tests/test_helpers.py tests/test_review_findings.py || exit 1

  # Rifiuto e recupero delle statistiche
  docker compose run --rm --no-deps -T "$service" python -m pytest --no-cov -p no:cacheprovider \
    tests/test_coordinator_resilience.py \
    -k 'rejected_statistics or legacy_statistics_prepare or statistics_firmware_error' || exit 1

  # Fase comunicata dal firmware e codice di errore
  docker compose run --rm --no-deps -T "$service" python -m pytest --no-cov -p no:cacheprovider \
    tests/test_sensor_washing_machine.py::test_firmware_phase_reliability_is_model_scoped \
    tests/test_sensor_washing_machine.py::test_undocumented_firmware_error_code_is_preserved || exit 1
done
```

Per la suite completa usa `docker compose run --rm --no-deps -T test-2025-10-4`
e `docker compose run --rm --no-deps -T test`. Ogni ambiente deve raggiungere
una copertura delle righe di almeno **99,50%** per `custom_components.candy`.
La soglia è attiva anche con pytest diretto. Le selezioni sopra usano
`--no-cov` per eseguire soltanto i casi mirati.
La [guida della pipeline](ci.md) documenta anche Hassfest, HACS, lo ZIP manuale e le condizioni per la pubblicazione.

### Collaudo del 21 dicembre 2026 — Home Assistant 2026.12.3

Build installata durante le prove: `2694942`, già verificata dal run 19. Modello `CBDO485TWME/1-S`, interfaccia `3D_DUAL`.

| Prova reale | Riscontro |
| --- | --- |
| Selettore fisico portato su OFF | Plancia: spenta/non raggiungibile, avvio e arresto indisponibili; ultimo dato separato dalla telemetria confermata. |
| Selettore riattivato, senza aggiornamento manuale | Prima nuova lettura alle 16:07:29; richiesta automatica delle statistiche; alle 16:08:54 stato In attesa, controllo remoto attivo e avvio disponibile. |
| Contatori di lavaggio e asciugatura | Entità presenti; il contatore visualizzato resta non disponibile. Nessun valore fittizio. |
| Diagnostica di sola lettura del protocollo legacy (16:11:14–16:11:30) | `http-prepareStatistics.json`: HTTP 200, risposta `ERROR`. Dopo 15 secondi, `http-getStatistics.json`: HTTP 200, risposta `ERROR`. Nessun comando di ciclo inviato. |
| Plancia, coerenza accessoria | La descrizione di una ricetta aggiuntiva può rimanere associata a un programma standard; lo stato dedotto dall'assorbimento può essere incongruente con 0 W. Da verificare e correggere separatamente. |

Il test dimostra recupero automatico della telemetria sul modello reale, ma **non** disponibilità dei contatori: un'attesa di 15 secondi non ha risolto il rifiuto della preparazione. Il candidato successivo rileva il rifiuto esplicito, limita la procedura al modello verificato, evita di attendere inutilmente dopo `ERROR` e conserva l'eventuale telemetria ancora valida senza modificarne l'ora di lettura. I tentativi di lettura restano limitati e i contatori mancanti restano sconosciuti. Agli altri modelli viene mantenuta la procedura legacy precedente. Le regressioni dedicate verificano il rifiuto della preparazione, la conservazione dei dati confermati e la compatibilità con gli altri modelli. I [comandi di riproduzione](#regressioni-riproducibili-in-docker) usano le selezioni della suite corrente. Il run 24 ha poi verificato la suite completa del candidato.

#### Esito del candidato successivo

- [GitHub Actions, run 24](https://github.com/Victtor968/VZ-Candy/actions/runs/50832325263), commit `1096b1d4ec63781f4a29898bbdce2276c1f60706`: **1607 test superati**, copertura del codice riportata 99%, Ruff, Ruff Format, ty e Hassfest positivi.
- Installazione del commit verificato su Home Assistant 2026.12.3: manifest SHA-256 confrontati, modificati soltanto `__init__.py` e `client/__init__.py`, backup del codice precedente, `ha core check` riuscito. Riavvio Core alle 16:29:23.
- Prima lettura reale alle 16:30:28, rifiuto esplicito della preparazione dopo tre tentativi alle 16:30:36.861; nuova lettura reale alle 16:32:00, stato In attesa e avvio disponibile. Non è stato osservato il precedente timeout di 40 secondi in questa prova. Il firmware continua però a non fornire i contatori.
- Plancia: riga della descrizione del programma aggiuntivo resa condizionale allo stato dello switch NFC. Provata visibilità con switch acceso e assenza con switch spento; ripristinato lo stato iniziale senza avviare un ciclo. La corrispondenza tra singola ricetta selezionata e sua descrizione resta da validare separatamente. In standby il sensore di assorbimento è tornato coerente con 1,4 W.
- Gli avvisi del firmware 255 e della ricetta non associata `NEW_CLOTHES` erano ancora aperti. Le prove successive documentano la centrifuga fisica, la ricezione della notifica e la conclusione del ciclo. La release non è stata pubblicata.

#### Candidato 1e88139 — regressioni su catalogo e impostazioni dei programmi

- [Run 26](https://github.com/Victtor968/VZ-Candy/actions/runs/50844247913): il test aggiunto prima della correzione fallisce perché `NEW_CLOTHES` non risolve il nome di catalogo `RAPID_30`. Il [run 27](https://github.com/Victtor968/VZ-Candy/actions/runs/50844399544) supera la suite dopo l'aggiunta dell'alias come ultimo fallback, senza cambiare le priorità già esistenti.
- Difetto riprodotto sulla plancia reale: selezionando Sport – Costumi e Bikini e spegnendo Programmi aggiuntivi, il programma tornava Smart Fi ma temperatura 30 °C e centrifuga indisponibile rimanevano associate alla ricetta. Il [run 28](https://github.com/Victtor968/VZ-Candy/actions/runs/50845999718) riproduce l'errore nel contesto nativo Home Assistant (60 °C invece di 40 °C). Il run 29 ha rilevato una regressione nella semantica del getter; il codice è stato adattato senza modificare gli assert preesistenti.
- [Run 30](https://github.com/Victtor968/VZ-Candy/actions/runs/50847247433), commit `1e88139842e68f4ce1d95a584db79579fb8edaef`: **1613 test superati**, copertura del codice riportata 99%, Ruff lint, Ruff Format, ty e Hassfest positivi.
- Installato lo stesso commit su Home Assistant 2026.12.3, confrontando i manifest SHA-256 e preservando backup di `select.py` e `client/parent_to_program.json`. `ha core check` riuscito. Riavvio alle 17:38:52; nuova lettura reale alle 17:40:13 e successiva abilitazione dei comandi senza aggiornamento manuale.
- Verifica reale a lavatrice in attesa: la ricetta **Speciali – Capi nuovi** compare nel selettore con descrizione e temperatura 20 °C. Disattivando Programmi aggiuntivi tornano Smart Fi, 90 °C e 400 giri/min; medesimo esito ripetendo Sport – Costumi e Bikini. Nessun ciclo avviato durante queste prove di selezione. L'avvio fisico della ricetta Capi nuovi non è stato provato.
- Il firmware continua a rigettare la preparazione delle statistiche (rifiuto osservato nuovamente alle 17:31:01); il codice di errore 255 rimane un dato grezzo non interpretato. Non sono stati inventati valori dei contatori.
- Dopo il collaudo dei selettori, avvio confermato del Rapid 14 sulla build candidata alle 17:43:19; 30 °C, 800 giri/min, 14 minuti iniziali. Il ciclo è stato completato; esito dettagliato di seguito.

**Ciclo Rapid 14 concluso — test hardware del candidato 1e88139**

La prova è durata 19 min 14 s tra le prime letture confermate di avvio (17:43:19) e fine (18:02:33), nonostante la durata nominale di 14 min. Non è stato premuto il pulsante di aggiornamento manuale durante il ciclo; l'automazione ausiliaria di recupero non era intervenuta (ultima esecuzione precedente al ciclo). Sono state campionate 41 letture con timestamp distinti; la tabella indica la prima lettura osservata per ogni residuo, non necessariamente ogni poll.

| Residuo rilevato | Ora (CET) | Fase comunicata dal firmware |
| ---: | --- | --- |
| 14 min | 17:43:19 | Lavaggio |
| 13 min | 17:44:25 | Lavaggio |
| 12 min | 17:45:30 | Lavaggio |
| 11 min | 17:46:33 | Lavaggio |
| 10 min | 17:47:59 | Lavaggio |
| 9 min | 17:49:03 | Risciacquo |
| 8 min | 17:50:07 | Risciacquo |
| 7 min | 17:52:15 | Ultimo risciacquo |
| 6 min | 17:54:23 | Ultimo risciacquo |
| 5 min | 17:56:30 | Lavaggio |
| 4 min | 17:57:35 | Lavaggio |
| 3 min | 17:58:38 | Lavaggio |
| 2 min | 17:59:42 | Lavaggio |
| 1 min | 18:00:46 | Lavaggio |
| 0 min | 18:02:33 | Fine |

- Avvio fisico confermato dall'utente; il display ha mostrato 7 minuti quando anche HA riportava 7, prima della lettura successiva a 6. Risciacquo e scarico osservati fisicamente. La centrifuga ad alta velocità è stata confermata dall'utente mentre le letture delle 18:00:46 e 18:01:07 riportavano ancora Lavaggio. Non si può dichiarare verificata la fase centrifuga: la decodifica esistente associa il codice 2 a Wash e il 10 a Spin. Non è giustificato rimappare indiscriminatamente il codice 2.
- Alle 18:02:33 stato `Finished`, fase Fine, residuo 0. La centrifuga e la conclusione fisica sono state confermate dall'utente. Durante il tentativo delle statistiche finali i comandi restano temporaneamente bloccati, poi lo stato Terminato ritorna confermato. La presa indica standby.
- Traccia dell'automazione **Lavatrice – Notifica fine lavaggio** alle 18:02:33: invio via `mobile_app_iphone` eseguito. L'utente conferma la ricezione sull'iPhone.
- Rifiuto del firmware per le statistiche dopo tre tentativi alle 18:02:41.566; contatori non disponibili. Persistono anche il codice errore grezzo 255 e la fase inesatta durante la centrifuga. Nessun nuovo avviso di associazione NEW_CLOTHES dopo la correzione.
- La dicitura della fase nella scheda locale è stata modificata in "Fase comunicata da Candy", verificata dopo ricarica. Il cambiamento è solo presentazionale: non altera i codici di fase. Rimangono da approfondire la semantica della fase sul firmware, il rifiuto delle statistiche, il codice 255 e la migrazione HACS prima della release. Non sono stati verificati fisicamente gli altri modelli.

**Ciclo Scarico e Centrifuga concluso — seconda prova hardware del candidato 1e88139**

- Programma Pr=9, centrifuga impostata a 800 giri/min, senza riscaldamento. Alle 18:24:16 il primo tentativo non è stato inviato perché il pulsante di avvio non era disponibile; nessuna ripetizione automatica del comando. Dopo una nuova lettura e conferma, il ciclo è partito; prima lettura Running alle 18:26:20 con 10 min residui.
- L'utente ha confermato scarico, distribuzione del carico e centrifuga fisica. Alle 18:31–18:32, durante la centrifuga, il display fisico e HA indicavano 9 min. Il debug temporaneo, abilitato con consenso e disabilitato a fine prova, ha confermato Pr=9, PrPh=2 (Wash), MachMd=2 (Running), SpinSp=8 (valore impostato, non velocità misurata), Err=255 e RemTime=9. Le letture successive hanno mantenuto PrPh=2 anche durante la centrifuga, con residuo decrescente. APSfreq e motS non erano presenti nei pacchetti osservati: non è possibile dedurre in modo affidabile la fase fisica.
- Alle 18:39:52 PrPh=5, MachMd=7 (Finished), SpinSp=0 e RemTime=2 grezzo. HA ha correttamente riportato residuo 0 e ciclo terminato, dopo 13 min 32 s dall'avvio confermato. L'utente ha verificato la conclusione fisica e la ricezione della notifica sull'iPhone. Assorbimento tornato allo standby (2,8 W).
- La preparazione delle statistiche finali è stata esplicitamente rifiutata dal firmware in tre tentativi (ultimo alle 18:40:00). Nessun contatore inventato. Il valore Err=255 si è ripetuto durante un ciclo riuscito, ma il suo significato resta non documentato; non equivale automaticamente a 0.
- L'utente riferisce che anche l'app Candy del proprio modello non mostra le fasi. Il dato PrPh resta disponibile come dato del firmware, non come certezza sulla fase fisica.
- Correzione in develop (commit 9713852): attributi firmware_phase_code e physical_phase_reliable=false sul solo modello CBDO485TWME/1-S con interfaccia 3D_DUAL; Err=255 mantiene il dato grezzo con l'attributo firmware_code_interpretation=unknown. Stati nativi e comportamento degli altri modelli invariati. Test di regressione aggiunti nel commit `a93f770`. [Selezione dei test per fase e codice errore](#regressioni-riproducibili-in-docker). [Run 34](https://github.com/Victtor968/VZ-Candy/actions/runs/50861342805): 1621 casi pytest raccolti, job Lint, Format and Test e Hassfest conclusi con successo. Il run 35 del verbale è anch'esso verde.
- Installato su HA 2026.12.3 il solo sensor.py del commit 9713852, dopo confronto SHA-256 del file originale e del candidato scaricato, backup e controllo ha core check superato. Riavvio Core alle 18:55; telemetria reale alle 18:56:28. Verificati nella UI i nuovi attributi: firmware_phase_code=0 e physical_phase_reliable=false sullo stato Stopped; sul sensore errore stato 255 e firmware_code_interpretation=unknown. Le 34 entità restano presenti. Non è stato avviato un altro ciclo.
- Marketplace: la registrazione installata punta ancora a ofalvai/home-assistant-candy, versione registrata 0.8.3, benché i file in esecuzione siano il candidato del fork. La finestra Disinstalla mostra che la configurazione Candy è in uso e offre Elimina e disinstalla; è stata annullata senza cancellare nulla. Nessun aggiornamento dal repository originale. Il cambio di proprietario del dominio non è ancora validato.
- Metadati di distribuzione in develop: commit 4dc8402 (documentazione e tracker del fork), 56dcbb7 (nome Marketplace VZ-Candy (Candy Simply-Fi)); dominio candy, versione e attribuzioni preesistenti invariati. Queste modifiche di metadati non sono ancora installate sul dispositivo. Nessun tag né release pubblicati.

#### Validazione Marketplace e sicurezza della migrazione

- Il workflow Lint in develop esegue anche la validazione ufficiale del pacchetto (hacs/action), con permessi di sola lettura (commit fa54242). Il [run 39](https://github.com/Victtor968/VZ-Candy/actions/runs/50865531214) ha segnalato topic del repository mancanti e Issues disabilitato; avviso relativo alla categoria nel manifest. Corretti i topic, abilitato Issues e aggiunta la categoria ufficiale appliances_cleaning (commit f6e379a).
- [Run 40](https://github.com/Victtor968/VZ-Candy/actions/runs/50866402711): **tutti i job superati**, inclusi Lint, Format and Test, Hassfest e Marketplace package validation. È verificata la validazione del pacchetto, non una nuova installazione.
- Aggiunta non distruttiva del fork come repository personalizzato nel Marketplace di Home Assistant 2026.12.3, riuscita. Il Marketplace offre però f479b93 del ramo principale, non il candidato in develop. Anche il comando Installa un'altra versione ha offerto solamente f479b93; finestra annullata senza installare nulla.
- Creato un backup completo locale prima della migrazione; verificati il tipo completo, la leggibilità del backup, il controllo gzip dell'archivio Home Assistant e la presenza di registri entità, dispositivi, voci di configurazione e automazioni. Non effettuato un ripristino reale. Nessuna disinstallazione sul sistema attivo.
- Per completare la prova di distribuzione occorre rendere selezionabile
  il candidato verificato e seguire i [criteri di migrazione in ambiente isolato](distribution.md#migration-acceptance-checks).

## 7. Sviluppo, crediti e licenza

Il lavoro di sviluppo rimane in `develop`; il ramo `main` e i tag stabili si aggiornano solo dopo revisione e collaudo. Le procedure di sviluppo originali sono descritte in [CONTRIBUTING.md](../CONTRIBUTING.md) e nel [README](../README.md).

- Progetto derivato: [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy).
- Fork: [Victtor968/VZ-Candy](https://github.com/Victtor968/VZ-Candy).
- Autori originali: [Olivér Falvai (@ofalvai)](https://github.com/ofalvai) e [Fabio Mauro (@bigmoby)](https://github.com/bigmoby). Il riconoscimento del loro lavoro non implica che siano manutentori del fork.
- Manutentore del fork: [Vittorio Zacca (@Victtor968)](https://github.com/Victtor968).
- Segnalazioni per VZ-Candy: [issue del fork](https://github.com/Victtor968/VZ-Candy/issues).
- Licenza: [MIT](../LICENSE.md), mantenendo gli avvisi di copyright e i crediti degli autori originali.

## 8. Prima release candidata (proposta v1.8.1, non pubblicata)

- Correzione del residuo sul modello verificato e polling nativo più frequente durante il ciclo.
- Telemetria confermata, protezioni dei comandi e gestione fail-safe delle risposte `NO GET`.
- Programmi aggiuntivi compatibili e diagnostica dei comandi non confermati.
- Richieste statistiche esplicite concorrenti sincronizzate; test aggiuntivi per regressioni e recupero.

La versione 1.8.1 è una proposta. La pipeline richiede la matrice, Hassfest, HACS e la corrispondenza tra tag e manifest. Il collaudo reale della revisione candidata e la migrazione attraverso Marketplace richiedono una verifica separata prima della pubblicazione.


### Diagnostica del firmware CBDO485TWME/1-S

Il valore grezzo di errore 255 rimane visibile, con interpretazione non verificata:
non equivale a zero e non sopprime gli errori documentati. La preparazione dei
contatori può essere esplicitamente rifiutata dal firmware; in quel caso non
si ripete la richiesta come se fosse un errore di rete. I contatori conservano
l'ultimo valore confermato oppure risultano sconosciuti. L'attributo
`statistics_status` distingue il dato storico (`firmware_rejected_cached`) da
quello mai ottenuto (`firmware_rejected`). La telemetria principale resta
indipendente e le soglie automatiche di manutenzione non avanzano sulla base
di una preparazione rifiutata. Una successiva lettura valida ripristina lo stato
normale.
