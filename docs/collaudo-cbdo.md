# Collaudo Candy CBDO485TWME/1-S del 22–23 dicembre 2026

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
