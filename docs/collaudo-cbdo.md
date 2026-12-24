# Collaudo Candy CBDO485TWME/1-S del 22–24 dicembre 2026

Prove su una lavasciuga Candy CBDO485TWME/1-S, interfaccia `3D_DUAL`, con
Home Assistant 2026.12.3. Le ore sono locali (CET). Questo resoconto sintetizza
i verbali di installazione, le letture confermate e le osservazioni
dell'operatore. Le prove riguardano le revisioni indicate in ogni sezione.

## Confronto della programmazione del ciclo combinato

Sul commit `ac6d708`, confrontando simply-Fi e Home Assistant con Special 49′
a 30 °C, 1.200 giri/min e due ore di ritardo, solo simply-Fi ha programmato
Pronto stiro. Le due prove di solo lavaggio e la prova combinata da Home
Assistant hanno restituito `DryT=0` e `RemTime=49`. Il combinato da simply-Fi
ha restituito `DryT=3` e `RemTime=129` con l'icona Pronto stiro sul display.
Il confronto riguarda la telemetria di programmazione. I comandi sono stati
annullati prima dell'avvio.

## Ciclo completo con Pronto stiro

Con `8b23094` è stato eseguito **Special 49′ con Pronto stiro**, a 30 °C e
1.200 giri/min. Durante il lavaggio il display e Home Assistant coincidevano
a 123 minuti. Il firmware ha poi indicato **Asciugatura** con un assorbimento
di circa 930 W. Il ciclo è terminato con `Finished`, fase `End` e zero minuti.

| Evento | Riscontro |
| --- | --- |
| Avvio, 22 dicembre alle 20:35:11 | Inizio registrato da Home Assistant |
| Asciugatura, 22 dicembre alle 21:27:03 | Fase firmware Asciugatura, 80 minuti residui |
| Fine, 23 dicembre alle 00:27:24 | `Finished`, fase `End`, 0 minuti, assorbimento 2,9 W |
| Durata effettiva | Circa 3 h 52 min tra avvio e fine rilevati |

Durante l'asciugatura `RemTime` è risalito da circa 65 a 151 minuti.
Il riscontro sul display a 123 minuti precede quel salto. Il display
dopo il salto e la ricezione della notifica per questo ciclo restano
senza riscontro. Home Assistant ha registrato l'esecuzione dell'automazione
di fine ciclo.

## Programmazioni di asciugatura annullate

Con `8b23094` ancora installato, Extra asciutto e quattro durate sono stati
provati con comandi locali diretti, Special 49′ e due ore di ritardo. I
valori in tabella arrivano dalle letture stabilizzate con ritardo confermato.

| Opzione di asciugatura | `DryT` | `RemTime` |
| --- | ---: | ---: |
| Extra asciutto | 1 | 219 min |
| 30 min | 8 | 79 min |
| 60 min | 7 | 109 min |
| 90 min | 6 | 139 min |
| 120 min | 5 | 169 min |

La macchina è tornata in attesa dopo ciascun annullamento. Nella prova da 90
minuti risultavano 40 °C in telemetria a fronte dei 30 °C richiesti. Nei casi
da 30 e 90 minuti la prima lettura precedeva la conferma del ritardo.
Queste prove attestano l'accettazione della programmazione. La ripetizione
sistematica di Extra asciutto e delle quattro durate dalla plancia dopo
l'installazione di `7d3b9ca` è rimasta incompleta.

## Partenza ritardata e annullamento dalla plancia

| Revisione | Prova | Riscontro |
| --- | --- | --- |
| `9f2869e` | Special 49′, Pronto stiro, 30 °C, 1.200 giri/min, ritardo 120 min | `RemTime=129`. L'orario stimato di avvio è rimasto fermo alle 14:43:03 per quattro letture confermate in 63 s. Dopo l'annullamento fisico la Candy è tornata in attesa. |
| `9f2869e` con plancia locale aggiornata | Special 49′, Pronto stiro, ritardo 120 min | La scheda mostrava 129 min. **Annulla partenza** dalla plancia ha riportato la macchina in attesa e il ritardo selezionato è tornato visibile come anteprima. |
| `dacc48e` | Sensore del ritardo prima, durante e dopo una programmazione | 0 → 120 → 0 min. In attesa `DelVal=255` indica qui ritardo assente. Durante la programmazione `DelVal=2` corrisponde a due ore. |
| `dacc48e` con plancia locale aggiornata | Special 49′, Pronto armadio, 40 °C, 1.200 giri/min, ritardo 120 min | La plancia mostrava 15:56 e una durata di 3 h 19 min (`RemTime=199`). Annullamento dalla plancia confermato, sensore a 0 e ritorno all'anteprima. |

Home Assistant ricava l'orario dalla prima lettura confermata con partenza
programmata e ritardo positivo. Mantiene l'orario durante quella
programmazione. Un ricaricamento dell'integrazione può ricostruire la stima.
`RemTime` è la durata stimata del ciclo e può cambiare durante l'esecuzione.
Le prove di ritardo qui riportate sono state annullate prima della partenza.

## Installazione di 125d47f

L'installazione manuale su Home Assistant 2026.12.3 ha verificato l'integrità
dei 49 file, il riavvio di Core, la presenza delle 34 entità con gli stessi
identificativi e una nuova lettura reale con la macchina in attesa.
Le statistiche continuavano a riportare il rifiuto del firmware, come prima
dell'installazione. Il collaudo dei comandi fisici su `125d47f` resta aperto.
La [CI del commit](https://github.com/Victtor968/VZ-Candy/actions/runs/51392133907)
ha eseguito 1.698 test per versione Home Assistant con dati simulati.

## Collaudo di 27d8cf0 del 24 dicembre 2026

La revisione `27d8cf0` è stata installata su Home Assistant 2026.12.3
dopo un backup completo verificato e una prova di rollback sul Mac. I
checksum dei 50 file dell'integrazione coincidevano con il commit e le 34
entità hanno conservato gli identificativi. Core è tornato operativo dopo
un controllo della configurazione senza errori o avvisi.
La [CI del commit](https://github.com/Victtor968/VZ-Candy/actions/runs/51534907886)
ha superato 1.720 test per ciascuna versione Home Assistant, con copertura
del 99,90% su 2025.10.4 e del 99,87% su 2026.12.3, Hassfest e HACS.
Queste verifiche automatizzate usano dati simulati.

### Ciclo combinato selezionato come Rapido 30 con Pronto stiro

L'operatore ha selezionato **Rapido 30, lavaggio e asciugatura, 30 °C,
1.400 giri/min e Pronto stiro**, e ha avviato il ciclo dalla plancia.
L'indicatore Pronto stiro sul display fisico è stato confermato.
La [schermata della selezione](VZ-Candy-IT.md#selezione-prima-dellavvio)
documenta le impostazioni richieste. Durante il monitoraggio sono stati letti
gli stati già esposti da Home Assistant senza inviare comandi alla Candy.

| Ora locale (CET) | Stato e fase comunicati dal firmware | Codice fase | Residuo |
| --- | --- | ---: | ---: |
| 09:54:10 | Running, Lavaggio | 2 | 110 min |
| 10:09:42 | Running, Risciacquo | 3 | 93 min |
| 10:16:27 | Running, Ultimo risciacquo | 4 | 89 min |
| 10:19:22 | Running, Lavaggio | 2 | 87 min |
| 10:30:13 | Running, Asciugatura | 6 | 80 min |
| 11:38:42 | Running, Asciugatura (`dry_target=cooldown`, raffreddamento) | 6 | 10 min |
| 11:56:10 | Finished, Fine | 5 | 0 min |

Il ciclo combinato è arrivato a fine con la fase `End` e la potenza della
presa è scesa a circa 2,7 W. La durata tra la prima lettura Running e la
prima lettura Finished è stata di **2 h 02 min**, 12 minuti in più dei
110 minuti iniziali stimati dal firmware. L'asciugatura è stata rilevata
36 min 03 s dopo l'avvio e il successivo intervallo fino a fine ciclo è stato
di 1 h 25 min 57 s. L'ultimo minuto indicato è rimasto tale per 7 min 46 s.
Tra le letture confermate il tempo residuo non è aumentato.

| Misura | Risultato |
| --- | ---: |
| Campioni complessivi di Home Assistant | 492 |
| Campioni tra le prime letture Running e Finished (incluse) | 482 |
| Letture firmware distinte confermate durante il ciclo | 341 |
| Campioni senza telemetria confermata durante il ciclo | 0 |
| Errori di acquisizione degli stati HA | 0 |
| Intervallo mediano tra letture distinte | 21,9 s |
| Intervallo massimo tra letture distinte | 22,36 s |
| Picco di potenza prima dell'asciugatura | 1.465,5 W |
| Picco di potenza durante l'asciugatura | 981,8 W |
| Differenza del contatore giornaliero della presa tra inizio e fine | 1,109 kWh |

Gli orari indicano le prime letture delle transizioni, che possono seguire
gli eventi fisici di alcuni secondi. L'assorbimento proviene da una presa
indipendente. L'operatore non era presente durante l'asciugatura, quindi
la durata sul display fisico e il risultato di asciugatura dei capi non
sono stati verificati direttamente.

L'automazione di notifica ha registrato una nuova attivazione alle 11:56:10.
La ricezione sul telefono resta da confermare. I due contatori di lavaggi
e asciugature erano sconosciuti con `statistics_status=firmware_rejected`
sia prima sia dopo il ciclo.

### Anomalie osservate e verifiche aperte

- Durante il ciclo, il sensore mostrava **Rapid 14** a fronte del Rapido
  30 selezionato dall'operatore. Home Assistant riportava il registro
  programma pari a 4, senza `program_code` o `recipe_id` esposti dal
  sensore. Il fallback del codice usa la prima corrispondenza del catalogo
  per posizione quando il codice esatto manca. La corrispondenza con la
  ricetta effettiva resta da verificare.
- Dopo l'ultimo risciacquo il firmware è tornato a riportare Lavaggio.
  La fase fisica in quel momento non è stata osservata durante questa prova.
- Il sensore del ritardo mostrava 15.300 minuti durante il ciclo immediato
  e alla conclusione. Il valore è compatibile con la conversione
  `255 × 60`. Non è stata acquisita una lettura diretta del registro
  grezzo `DelVal` durante il monitoraggio.
- `Err=255` è rimasto visibile durante il ciclo, con significato non
  verificato.

La prova attesta il completamento osservato del ciclo combinato su questo
modello e sulla revisione indicata, con le anomalie di telemetria sopra
descritte. I campioni originali, le osservazioni e gli SHA-256 sono conservati
nell'archivio privato di collaudo.
