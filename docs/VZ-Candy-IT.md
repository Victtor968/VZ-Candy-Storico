# VZ-Candy — Guida italiana

> **Stato del progetto: sviluppo e collaudo.** Questa guida riguarda il ramo `develop` e non annuncia una release stabile. La build iniziale deriva da Candy Simply-Fi 1.8.0 (commit `3da115a2`); la nuova build di sviluppo per il secondo collaudo è il commit `e88c73b`.

VZ-Candy è un fork indipendente di [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy), per Home Assistant. Conserva la licenza MIT e il dominio `candy`, così da mantenere la compatibilità con le configurazioni esistenti. Non è un prodotto ufficiale Candy, Hoover o Haier.

## 1. Obiettivi e compatibilità

Il fork nasce per mantenere sotto controllo le correzioni, verificare gli aggiornamenti prima dell'installazione e migliorare la gestione della lavasciuga tramite Home Assistant.

| Modello | Interfaccia | Stato del collaudo |
| --- | --- | --- |
| Candy CBDO485TWME/1-S | `3D_DUAL` | Avvio remoto e residuo verificati su hardware reale; collaudo completo in corso |
| Altri modelli Simply-Fi | Diverse | Compatibilità ereditata dall'originale; non ricollaudata integralmente nel fork |

La prova hardware è stata eseguita con Home Assistant 2026.12.2. Non equivale a una certificazione di compatibilità con tutti i modelli, firmware o versioni di Home Assistant. Per altre famiglie fare riferimento alla [matrice originale](../README.md#compatibility-note).

### Correzioni introdotte nel fork

- Interpretazione del registro `RemTime` in minuti per il modello CBDO485TWME/1-S con interfaccia `3D_DUAL`. La conversione da secondi resta quella predefinita per gli altri modelli.
- Disponibilità dei pulsanti di lavaggio subordinata allo stato del coordinatore, alla conferma di una lettura reale, al controllo remoto e all'assenza di una scrittura in corso.
- Il coordinatore distingue una lettura riuscita da uno stato mantenuto in cache in seguito a timeout o errori. La cache non costituisce da sola un'autorizzazione all'invio di un comando.
- Ricontrollo della disponibilità nel percorso di invio dei comandi dei pulsanti. Queste modifiche non sostituiscono le protezioni fisiche dell'elettrodomestico e non attestano ogni possibile condizione interna.

- Letture riuscite tracciate separatamente dalla cache tramite `last_successful_read` e `telemetry_confirmed`; comandi lavatrice rifiutati anche quando la conferma ha più di 90 secondi.
- Polling di 20 secondi durante il ciclo per il modello CBDO485TWME/1-S; intervallo ordinario di 60 secondi per gli altri casi, con gestione offline ereditata dall'integrazione.
- Lettura delle statistiche distinta dall'invio di un comando: il blocco viene rilasciato e il coordinatore notificato anche in caso di errore, poi viene richiesta una nuova lettura.
- Costruzione di `DeviceInfo` tramite argomenti del costruttore, senza la sintassi da dizionario deprecata in HA 2026.12. Il timestamp della lettura reale è escluso dagli attributi registrati dal Recorder.

## 2. Installazione e aggiornamenti

### Prima di iniziare

- Verificare che l'elettrodomestico sia già connesso alla rete locale e raggiungibile da Home Assistant.
- Predisporre un backup della configurazione e dell'intera cartella `custom_components/candy`. Se si modifica anche Lovelace, salvare la relativa plancia.
- Eseguire i primi test in un ambiente separato; sul sistema reale installare solo revisioni esaminate e durante una fase di inattività dell'elettrodomestico.

### Installazione di sviluppo (manuale)

1. Scaricare il sorgente dal [repository VZ-Candy](https://github.com/Victtor968/VZ-Candy), selezionando il commit o il tag concordato, non un ramo aggiornabile senza controllo. In questa fase non esiste ancora una release stabile.
2. Estrarre la cartella `custom_components/candy` dal pacchetto e sostituire quella presente nella configurazione di Home Assistant, conservando il backup fuori dalla directory delle integrazioni attive. Non installare il fork in parallelo con l'integrazione originale: entrambi usano il dominio `candy`.
3. Controllare la configurazione (su Home Assistant OS/Supervised, ad esempio `ha core check`). Se il controllo fallisce, ripristinare il backup prima di riavviare.
4. Riavviare Home Assistant e controllare il caricamento dell'integrazione, i log, le entità e la configurazione esistente.
5. Se l'integrazione non è già configurata, aggiungere **Candy** da Impostazioni → Dispositivi e servizi → Aggiungi integrazione; inserire l'IP locale dell'elettrodomestico e seguire il flusso di configurazione. Il controllo completo, se supportato, richiede il catalogo programmi e può comportare un'autenticazione iniziale Simply-Fi. Non inserire credenziali in file di configurazione pubblici.

### HACS / Marketplace (da validare prima della release)

La distribuzione del fork tramite repository personalizzato sarà documentata e verificata quando sarà disponibile un pacchetto stabile. Non cercare semplicemente Candy dal catalogo originale per aggiornare VZ-Candy: si rischia di sovrascrivere i file modificati. Durante il collaudo non applicare aggiornamenti dell'originale. Il passaggio dovrà mantenere le entità, il dominio e la configurazione esistenti senza duplicare l'integrazione.

### Polling nativo di Home Assistant

Verificare nelle opzioni di sistema della voce Candy che **Abilita il rilevamento delle variazioni** sia attivo. Se è disabilitato, la frequenza configurata nel coordinatore non basta: la plancia riceve aggiornamenti soltanto attraverso altre richieste. Una eventuale automazione di recupero deve interrogare lo stato solo se necessario, senza inviare comandi di lavaggio o usare l'assorbimento per simulare il residuo.

### Ripristino

Se si verificano errori, interrompere le modifiche, attendere che l'elettrodomestico sia inattivo, ripristinare la cartella precedente, verificare la configurazione e riavviare Home Assistant. Se necessario ripristinare anche la plancia dal backup. Verificare nuovamente disponibilità e log. Non rimuovere l'integrazione né l'archivio delle entità solo per eseguire un rollback del codice.

## 3. Utilizzo quotidiano

Il controllo remoto deve essere abilitato fisicamente dalla lavatrice, secondo le indicazioni del modello. Home Assistant non deve eludere il consenso locale, il blocco oblò o le altre protezioni del dispositivo.

1. Preparare il cestello, chiudere l'oblò e verificare acqua e alimentazione.
2. Selezionare il programma e i parametri disponibili: temperatura, centrifuga, ritardo e, dove supportata, asciugatura.
3. Controllare che la telemetria sia recente e che il pulsante di avvio risulti disponibile. Confermare l'avvio solo dopo aver verificato il programma.
4. Durante il ciclo verificare lo stato, la fase e il tempo residuo. Le impostazioni non modificabili devono risultare indisponibili; il comando di arresto è proposto se consentito dalla macchina.
5. Attendere la conclusione effettiva del ciclo prima di preparare un nuovo lavaggio. Se il controllo remoto viene disattivato, riabilitarlo dal pannello quando necessario.

Il residuo è una stima generata dall'elettrodomestico, non un timer locale che diminuisce obbligatoriamente ogni 60 secondi. L'aggiornamento dipende dalla frequenza di interrogazione, dalle fasi del programma e dalla risposta del firmware. In caso di dati obsoleti aggiornare lo stato, senza ripetere alla cieca un comando già inviato.

## 4. Plancia Home Assistant

La plancia utilizzata nel collaudo è una configurazione Lovelace separata dall'integrazione, con:

- stato, fase, minuti residui e parametri impostati;
- disponibilità di avvio/arresto, controllo remoto e indicazione di dato HA non recente;
- selettori e opzioni native compatibili con il programma;
- pulsanti condizionali con conferma esplicita;
- aggiornamento manuale dello stato e monitoraggio automatico;
- assorbimento e consumi rilevati da una presa con misurazione elettrica indipendente.

I sensori di potenza e gli identificativi delle entità sono specifici dell'installazione, non fanno parte del pacchetto Candy. I template della plancia personalizzata non sono ancora distribuiti con il fork. Si possono utilizzare come punto di partenza gli [esempi originali](../dashboard/README.md), adattandoli alle entità effettive e alla lingua. Non confondere l'ora di aggiornamento dell'entità HA con una prova autonoma di comunicazione riuscita.

## 5. Diagnostica e segnalazioni

- Se il comando non è disponibile: verificare alimentazione, rete, posizione del selettore, controllo remoto e aggiornamento dello stato.
- Se il tempo residuo è anomalo: annotare modello, tipo interfaccia, firmware (se disponibile), programma, valore mostrato sul display e valore HA alla stessa ora.
- Consultare i log di Home Assistant prima di reinstallare. Per la diagnostica della comunicazione il progetto originale mette a disposizione `tools/simplyfi.py`; consultare la relativa documentazione prima dell'uso.
- Non pubblicare IP o MAC privati, seriali, credenziali, chiavi di cifratura, token, configurazioni complete o log non verificati. Non esporre l'API locale dell'elettrodomestico a Internet.
- Segnalare problemi specifici del fork su [GitHub](https://github.com/Victtor968/VZ-Candy/issues), se la funzione Issues è abilitata. Allegare solo dati necessari e anonimizzati.

## 6. Piano di collaudo prima della prima release

| Prova | Stato |
| --- | --- |
| Controllo integrità dei file, backup e `ha core check` | Superato |
| Avvio e riavvio HA con build di sviluppo | Superato |
| Conversione unità del residuo: 6 scenari isolati | Superato |
| Disponibilità comandi: 16 combinazioni isolate; 15 invii rifiutati | Superato |
| Selezione modello/interfaccia: 6 scenari isolati | Superato |
| Programma Rapid 14, 30 °C, 800 giri/min, senza asciugatura | Avvio verificato |
| Aggiornamento residuo e confronto col display (12 min) | Verificato durante il ciclo |
| Passaggio automatico da lavaggio a risciacquo | Verificato |
| Fine ciclo e residuo finale (0 min) | Verificato dopo aggiornamento manuale |
| Rilevamento automatico tempestivo della fine ciclo e ripristino dello stato/comandi | Primo ciclo non superato; secondo collaudo in corso |
| Regressioni isolate su polling, freschezza, timeout, statistiche, pulsanti e DeviceInfo (12 prove) | Superate |
| Verifica integrità dell'archivio e riavvio HA della build e88c73b | Superata |
| Arresto e nuovo avvio su hardware reale | Da eseguire |
| Perdita/ripristino della comunicazione, senza bypass delle protezioni | Da eseguire |
| Suite completa di test HA, lint, validazione e distribuzione HACS | Da eseguire |

**Esito della prova reale Rapid 14:** avvio confermato; residuo da 14 a 12 minuti, con 12 minuti confermati anche sul display fisico; successivo passaggio al risciacquo. Il residuo è rimasto a 8 minuti per alcuni minuti e la lettura manuale ha riportato 5 minuti, poi il monitoraggio automatico ha aggiornato a 4. Al termine fisico del lavaggio la plancia riportava ancora 4 minuti. Dopo una lettura manuale il sensore ha restituito 0 minuti e la fase `Fine`, ma lo stato generale mostrava `Sending command` e i pulsanti di avvio/arresto erano indisponibili. Il riscontro indipendente dell'assorbimento in standby è coerente con la fine del ciclo. Occorre distinguere tempi di polling, risposta del dispositivo e traduzione/mappatura dello stato; non si attribuisce ancora una causa al difetto. Da verificare anche la localizzazione di `Last rinse` e `Sending command`.

**Diagnosi e secondo collaudo:** la preferenza di sistema HA `pref_disable_polling` era attiva (polling disabilitato), mentre l'automazione locale interrogava il dispositivo ogni tre minuti. Il polling nativo è ora riabilitato; il monitor esterno interviene solo quando il ciclo/assorbimento indica attività e la lettura manca da almeno 45 secondi. Nel secondo ciclo sono state osservate letture reali automatiche anche a residuo invariato. Il completamento del ciclo resta da verificare. Durante il risveglio sono stati registrati una risposta transitoria `NO GET` e un codice di errore 255 non riconosciuto; la comunicazione è poi ripresa autonomamente. Non si presume che questi codici siano innocui su tutti i firmware.

I test isolati non sostituiscono la suite completa. Le GitHub Actions sono inizialmente disabilitate nel fork. Prima di pubblicare: revisionare i workflow, attivare ed eseguire i controlli previsti, correggere gli esiti negativi e verificare gli avvisi di compatibilità HA (tra cui l'API DeviceInfo deprecata e un programma scaricabile non associato al catalogo). Non generare tag di release fino al completamento del collaudo.

## 7. Sviluppo, crediti e licenza

Il lavoro di sviluppo rimane in `develop`; il ramo `main` e i tag stabili si aggiornano solo dopo revisione e collaudo. Le procedure di sviluppo originali sono descritte in [CONTRIBUTING.md](../CONTRIBUTING.md) e nel [README](../README.md).

- Progetto derivato: [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy).
- Fork: [Victtor968/VZ-Candy](https://github.com/Victtor968/VZ-Candy).
- Licenza: [MIT](../LICENSE.md), mantenendo gli avvisi di copyright e i crediti degli autori originali.

Questa guida è in aggiornamento e verrà rivista insieme al primo changelog di release.
