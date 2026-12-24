# VZ-Candy — Guida italiana

VZ-Candy è un fork indipendente di [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy), per Home Assistant. Conserva la licenza MIT e il dominio `candy`, così da mantenere la compatibilità con le configurazioni esistenti. Non è un prodotto ufficiale Candy, Hoover o Haier.

[Installazione e aggiornamenti](#2-installazione-e-aggiornamenti) ·
[Utilizzo quotidiano](#3-utilizzo-quotidiano) ·
[Plancia](#4-plancia-home-assistant) ·
[Diagnostica](#5-diagnostica-e-segnalazioni)

## 1. Obiettivi e compatibilità

Il fork nasce per mantenere sotto controllo le correzioni, verificare gli aggiornamenti prima dell'installazione e migliorare la gestione della lavasciuga tramite Home Assistant.

| Modello | Interfaccia | Stato del collaudo |
| --- | --- | --- |
| Candy CBDO485TWME/1-S | `3D_DUAL` | Avvio, residuo, fine ciclo, programmi aggiuntivi, arresto, cicli completi con asciugatura e programmazioni ritardate annullate. [Verbale per revisione](collaudo-cbdo.md) |
| Altri modelli Simply-Fi | Diverse | Compatibilità ereditata dall'originale; non ricollaudata integralmente nel fork |

Per le altre famiglie consulta la [matrice di compatibilità ereditata dall'originale](../README.md#compatibility-note). I [verbali](#6-collaudi-e-riferimenti) indicano il modello, la versione di Home Assistant e la revisione usata nelle singole prove.

### Letture e controlli remoti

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

### Schede Lovelace incluse

Il repository propone schede per lavatrici, lavasciuga, asciugatrici e
lavastoviglie, oltre alle schede dedicate alla manutenzione. La
[guida alle schede](../dashboard/README.md) descrive il requisito Mushroom,
l'installazione e l'adattamento degli identificativi delle entità.

<img src="images/dashboard_washing_machine.png" width="360" alt="Scheda Lovelace originale per il controllo di una lavatrice">

*Esempio originale per una lavatrice standard.*

### Plancia personalizzata usata nei collaudi

La plancia utilizzata nel collaudo è una configurazione Lovelace separata dall'integrazione, con:

- stato, fase, minuti residui e parametri impostati;
- disponibilità di avvio/arresto, controllo remoto e indicazione di dato HA non recente;
- selettori e opzioni native compatibili con il programma;
- pulsanti condizionali con conferma esplicita;
- aggiornamento manuale dello stato e monitoraggio di recupero opzionale;
- assorbimento e consumi rilevati da una presa con misurazione elettrica indipendente.

I sensori di potenza, le automazioni di recupero e gli identificativi delle
entità dipendono dall'installazione. I template della plancia personalizzata
mostrata nelle due schermate seguenti non sono ancora distribuiti con il fork.
Per le prove sulla CBDO485TWME/1-S si utilizza questa plancia locale.
Per riconoscere una lettura effettiva del firmware, controllare
`last_successful_read` e `telemetry_confirmed`.

#### Selezione prima dell'avvio

<img src="images/candy-program-selection-it.png" width="720" alt="Rapido 30 selezionato con lavaggio e asciugatura, 30 gradi, 1400 giri al minuto e Pronto stiro">

*Esempio di selezione Rapido 30 con lavaggio e asciugatura, 30 °C,
1.400 giri/min e Pronto stiro.*
[Prova del 24 dicembre su `27d8cf0`](collaudo-cbdo.md#collaudo-di-27d8cf0-del-24-dicembre-2026).

Controllare il riepilogo delle impostazioni prima di confermare l'avvio.
Durante il ciclo, la disponibilità dei comandi e i valori effettivi dipendono
dalle risposte della macchina.

#### Partenza ritardata confermata

<img src="images/candy-delayed-start-it.jpg" width="400" alt="Partenza confermata alle 15:56 per Special 49 con Pronto armadio, durata stimata 3 ore e 19 minuti, pulsante Annulla partenza">

*Esempio di Special 49′ con Pronto armadio, orario di avvio alle 15:56 e
durata stimata del ciclo di 3 h 19 min.*
[Prova su `dacc48e` con plancia locale aggiornata](collaudo-cbdo.md#partenza-ritardata-e-annullamento-dalla-plancia).

L'orario di avvio è calcolato a partire dalla prima lettura del ritardo
confermato dalla Candy. La durata stimata del ciclo è esposta a parte.
Il pulsante **Annulla partenza** permette di annullare la programmazione.
Dopo l'annullamento il ritardo selezionato può rimanere visibile come
anteprima.

Le due schermate si riferiscono a programmazioni distinte. Per tutti i
risultati delle prove fisiche già documentate, consultare il
[verbale del collaudo](collaudo-cbdo.md).

## 5. Diagnostica e segnalazioni

- Se il comando non è disponibile: verificare alimentazione, rete, posizione del selettore, controllo remoto e aggiornamento dello stato.
- Se il tempo residuo è anomalo: annotare modello, tipo interfaccia, firmware (se disponibile), programma, valore mostrato sul display e valore HA alla stessa ora.
- Consultare i log di Home Assistant prima di reinstallare. Se la voce Candy è già configurata, usare «Scarica diagnostica» dal menu della voce. La diagnostica oscura i campi di rete e le credenziali, oltre ai valori di testo libero delle risposte del dispositivo, conservando i valori numerici e di protocollo. Prima di allegare il file a una segnalazione pubblica, rileggerlo ed eliminare eventuali dati identificativi.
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

## 6. Collaudi e riferimenti

- [Collaudo sulla Candy CBDO485TWME/1-S](collaudo-cbdo.md) per ciclo combinato, partenza ritardata e revisione installata.
- [Storico dei collaudi](storico-collaudi.md) per le prime prove, le revisioni e i risultati storici della CI.
- [Verifiche HA Code Auditor RC3](collaudo-auditor-rc3.md) per i difetti riprodotti su entrambe le versioni di Home Assistant e i test di regressione.
- [Confronto con il progetto originale](riduzione-diff-upstream.md) per le modifiche ai file condivisi e i limiti della simulazione di aggiornamento.
- [Guida alla pipeline](ci.md) per test ripetibili in Docker e verifiche del pacchetto.

## 7. Sviluppo, crediti e licenza

Il lavoro di sviluppo rimane in `develop`; il ramo `main` e i tag stabili si aggiornano solo dopo revisione e collaudo. Le procedure di sviluppo originali sono descritte in [CONTRIBUTING.md](../CONTRIBUTING.md) e nel [README](../README.md).

- Progetto derivato: [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy).
- Fork: [Victtor968/VZ-Candy](https://github.com/Victtor968/VZ-Candy).
- Autori originali: [Olivér Falvai (@ofalvai)](https://github.com/ofalvai) e [Fabio Mauro (@bigmoby)](https://github.com/bigmoby). Il riconoscimento del loro lavoro non implica che siano manutentori del fork.
- Manutentore del fork: [Vittorio Zacca (@Victtor968)](https://github.com/Victtor968).
- Segnalazioni per VZ-Candy: [issue del fork](https://github.com/Victtor968/VZ-Candy/issues).
- Licenza: [MIT](../LICENSE.md), mantenendo gli avvisi di copyright e i crediti degli autori originali.
