# Guida per gli admin

Questa guida spiega come usare il bot che gestisce i nostri gruppi Telegram. Non serve
nessuna conoscenza tecnica: per ogni situazione trovi cosa fare e un esempio da copiare.

Indice:

1. [Cosa fa il bot da solo](#1-cosa-fa-il-bot-da-solo)
2. [Situazioni tipiche](#2-situazioni-tipiche)
3. [Quando il bot risponde "non riuscito"](#3-quando-il-bot-risponde-non-riuscito)
4. [Domande frequenti e limiti](#4-domande-frequenti-e-limiti)
5. [Elenco completo dei comandi](#5-elenco-completo-dei-comandi)

---

## Prima di iniziare: tre regole generali

* **I comandi funzionano solo per gli admin.** Se un utente normale scrive un comando, il
  bot lo ignora.
* **Molti comandi si usano "in risposta".** Significa: tieni premuto (o clic destro) sul
  messaggio dell'utente, scegli **Rispondi** e scrivi il comando. Il bot capisce così a chi
  ti riferisci.
* **Il bot cancella il tuo comando** dopo averlo eseguito, per non lasciare tracce nel
  gruppo. Se qualcosa non va, risponde con un breve messaggio che si cancella da solo dopo
  qualche secondo: leggilo subito.

---

## 1. Cosa fa il bot da solo

### Captcha per i nuovi utenti

Quando qualcuno entra nel gruppo, il bot lo silenzia e gli fa una domanda semplice con
quattro pulsanti. Le domande cambiano ogni volta, per esempio:

* "Quanto fa due più tre?"
* "Quante 🍎 ci sono? 🍎🍋🍎🍎"
* "Premi il pulsante con: gatto"

L'utente ha **3 minuti** per rispondere.

* **Risposta giusta:** l'utente può scrivere e il bot pubblica un messaggio di benvenuto.
* **Risposta sbagliata o tempo scaduto:** l'utente viene rimosso dal gruppo (kick). Non è
  bannato: se è una persona vera, può rientrare subito e riprovare.

Non devi fare niente. Se un utente si lamenta di essere stato rimosso, digli semplicemente di
rientrare e rispondere alla domanda entro 3 minuti.

### Periodo di prova di 24 ore

Molti spammer superano il captcha (spesso a mano) e scrivono pubblicità subito dopo. Per
questo, nelle prime **24 ore** dopo il captcha, il bot controlla i messaggi dei nuovi utenti.
Se un nuovo utente manda:

* un **link** (anche nella didascalia di una foto),
* un **messaggio inoltrato** da un altro gruppo o canale,
* un messaggio inviato **tramite un bot**,
* un messaggio con **3 o più menzioni** (@nome),

il bot cancella il messaggio, silenzia l'utente e manda nel **gruppo admin** una scheda come
questa:

> 🚨 **Possibile spam da un nuovo utente**
>
> Gruppo: Google Pixel Italia
> Utente: Mario (id 123456789)
> Motivo: link
>
> Il messaggio è stato cancellato e l'utente silenziato.
>
> *testo del messaggio*
>
> [✅ È a posto] [🔨 Banna]

**Cosa fare:** leggi il testo e premi uno dei due pulsanti.

* **✅ È a posto:** era un utente vero (per esempio ha condiviso un link utile). Il bot gli
  ridà la possibilità di scrivere e lo toglie dal periodo di prova.
* **🔨 Banna:** era spam. Il bot banna l'utente.

Dopo la scelta i pulsanti spariscono e la scheda mostra chi ha deciso, così gli altri admin
sanno che è già stato fatto. Solo gli admin del gruppo in cui è successo possono premere i
pulsanti. I messaggi normali, senza link, passano senza problemi.

### Slow mode (limite di messaggi consecutivi)

Se lo slow mode è attivo, chi scrive troppi messaggi di fila (senza che nessun altro scriva in
mezzo) viene silenziato per qualche secondo, con un messaggio come:

> @mario hai superato il limite di 3 messaggi consecutivi
> non potrai scrivere per 30 secondi
>
> Per favore, scrivi tutto in un unico messaggio la prossima volta.

Gli admin non sono mai limitati. Si attiva e disattiva con `/slow` (vedi sotto).

### Richiesta di aiuto con @admin

Se un utente scrive **@admin** in un messaggio, il bot:

* risponde all'utente "Grazie della segnalazione, ho avvisato gli admin del gruppo.";
* manda nel **gruppo admin** un messaggio fissato con il nome del gruppo e il link al
  messaggio.

**Cosa fare:** apri il link e guarda cosa succede. Per evitare abusi, lo stesso utente può
chiamare gli admin al massimo una volta ogni 10 minuti; se ci riprova, il bot gli risponde
"Gli admin sono già stati avvisati.".

### Compravendite

Se qualcuno scrive "vendo", "vende", "vendi" o "vendere", il bot risponde ricordando che per
gli annunci c'è il topic dedicato nel gruppo Google Pixel Italia e il bot degli annunci.

### Messaggi per gli admin nel gruppo di log

Nel **gruppo di log** il bot manda:

* ogni 5 minuti un **riepilogo** dei nuovi utenti (NEW USER, hanno superato il captcha) e di
  quelli usciti (LOST USER);
* un avviso **⚠️ Errore nel bot** se qualcosa va storto. Non serve fare niente: è
  un'informazione per chi si occupa del bot.

---

## 2. Situazioni tipiche

### È entrato uno spammer

Rispondi a un suo messaggio con:

```
/ban spam
```

L'utente viene bannato e non può rientrare. La parola dopo `/ban` è il motivo: è facoltativa,
ma aiuta a ricordare perché.

Se il messaggio è già stato cancellato, puoi indicare l'utente con il suo nome utente o con il
suo id (vedi [Bannare chi è già uscito](#bannare-o-rimuovere-qualcuno-senza-un-suo-messaggio)).

### Un utente esagera: un avvertimento (warn)

Rispondi a un suo messaggio con:

```
/warn linguaggio offensivo
```

Il bot scrive nel gruppo "Warn 1/3" con il motivo. Al **terzo warn** l'utente viene
**bannato automaticamente dopo 60 secondi**. I warn valgono solo nel gruppo in cui sono stati
dati.

* Per togliere un warn: rispondi a un suo messaggio con `/unwarn`.
* Per azzerare tutti i warn: rispondi con `/clearwarn`.
* Per vedere chi ha dei warn: `/warnlist` (il bot ti manda un file in privato, vedi
  [domande frequenti](#perché-non-mi-arriva-il-file-di-log-o-warnlist)).

### Un utente va silenziato

Rispondi a un suo messaggio con:

```
/mute
```

L'utente resta nel gruppo ma non può scrivere, finché un admin non risponde a un suo messaggio
con:

```
/unmute
```

Il silenziamento non ha scadenza: ricordati di toglierlo.

### Allontanare qualcuno senza bannarlo (kick)

Rispondi a un suo messaggio con:

```
/kick fuori tema
```

L'utente viene rimosso ma **può rientrare** (dovrà rifare il captcha). Utile come
avvertimento forte.

### Avvisare l'utente prima di rimuoverlo

Se vuoi che l'utente legga il motivo prima di essere rimosso, rispondi a un suo messaggio con:

```
/autoban pubblicità non consentita
```

oppure

```
/autokick ultimo avvertimento
```

Il bot scrive "Mario, sarai bannato (o kickato) dal gruppo fra 60 secondi per questo
motivo: ..." e dopo 60 secondi esegue.

### Bannare o rimuovere qualcuno senza un suo messaggio

`/ban`, `/kick` e `/unban` funzionano anche senza rispondere a un messaggio. Scrivi il comando
seguito da:

* il **nome utente**, con o senza @: `/ban @mario_rossi spam`
* oppure il suo **id** (un numero, lo trovi nei riepiloghi del gruppo di log):
  `/ban 123456789 spam`
* oppure, per chi non ha un nome utente, scrivi `/ban @` e inizia a scrivere il suo nome:
  scegli la persona dal menu che compare.

Il nome utente funziona solo per chi il bot ha già visto scrivere o entrare in quel gruppo. Se
il bot non riesce a capire con certezza di chi si tratta, non fa niente e ti spiega perché:
in quel caso usa l'id o rispondi a un suo messaggio.

### Togliere un ban

```
/unban @mario_rossi
```

oppure `/unban 123456789`. L'utente potrà rientrare nel gruppo (dovrà rifare il captcha).

### Fissare un messaggio

Rispondi al messaggio con:

```
/pin
```

### Il gruppo è troppo caotico: attivare lo slow mode

```
/slow
```

attiva lo slow mode con le impostazioni predefinite: al massimo **3 messaggi consecutivi**,
poi **30 secondi** di silenzio. Puoi scegliere i valori:

```
/slow 1 2 60
```

significa: attivo (1), al massimo 2 messaggi di fila, poi 60 secondi di silenzio. I messaggi
consentiti vanno da 1 a 5, i secondi da 10 a 300.

* Per disattivarlo: `/slow 0`
* Per vedere le impostazioni attuali: `/slow -ls`

### Scrivere un messaggio a nome del bot

```
/say Ricordiamo a tutti di leggere le regole del gruppo.
```

Il bot pubblica il testo e cancella il tuo comando. Se lo usi in risposta a un messaggio, il
bot risponde a quel messaggio. Puoi usare il grassetto scrivendo `<b>testo</b>` e il corsivo
con `<i>testo</i>`.

---

## 3. Quando il bot risponde "non riuscito"

Se un comando non va a buon fine, il bot risponde con un breve messaggio (che si cancella da
solo). Ecco cosa significano i più comuni:

| Messaggio del bot | Cosa significa | Cosa fare |
|---|---|---|
| Usa questo comando in risposta a un messaggio. | Il comando va scritto rispondendo a un messaggio dell'utente. | Tieni premuto sul suo messaggio, scegli Rispondi e riscrivi il comando. |
| Indica l'utente: rispondi a un suo messaggio, oppure scrivi il suo @username o il suo id. | Hai scritto `/ban` (o `/kick`, `/unban`) senza dire a chi. | Aggiungi il nome utente o l'id, oppure rispondi a un suo messaggio. |
| Utente @nome non trovato: rispondi a un suo messaggio o usa il suo id. | Il bot non ha mai visto quell'utente in questo gruppo. | Usa l'id o rispondi a un suo messaggio. |
| @nome non corrisponde più all'utente registrato... | L'utente ha cambiato nome utente. | Usa l'id o rispondi a un suo messaggio. |
| ... non posso agire su un amministratore o sul proprietario del gruppo | Hai provato a bannare, silenziare o rimuovere un admin. | Non si può: gli admin vanno gestiti a mano. |
| ... il bot non ha i permessi necessari in questo gruppo | Al bot mancano dei permessi da admin. | Avvisa chi gestisce il bot. |
| ... utente non trovato | L'utente non esiste o non è nel gruppo. | Controlla l'id o il nome utente. |
| Il messaggio è stato inviato a nome di un gruppo o di un canale: questo comando vale solo per gli utenti. | Hai risposto a un messaggio scritto "come canale" o da un admin anonimo. | Vedi [domande frequenti](#perché-il-bot-rifiuta-un-comando-su-un-messaggio-di-un-canale). |

Se un'azione ritardata (autoban, autokick, ban dopo 3 warn) non riesce, nel **gruppo admin**
arriva un messaggio "⚠️ ... non riuscito" con gruppo, utente e motivo.

---

## 4. Domande frequenti e limiti

### Perché non mi arriva il file di /log o /warnlist?

Questi comandi mandano un file **in chat privata**. Telegram non permette a un bot di
scriverti per primo: apri la chat privata con il bot e premi **Avvia** (o scrivi `/start`)
una volta sola. Da quel momento i file arriveranno. Se non l'hai fatto, il bot te lo ricorda
nel gruppo.

### Funziona nei topic?

Sì. Puoi usare tutti i comandi dentro qualsiasi topic. Le risposte del bot restano nello
stesso topic.

### Sono admin anonimo ("Resta anonimo"): cosa cambia?

Tutti i comandi funzionano, tranne `/log` e `/warnlist`: il bot non sa a chi mandare il file
in privato e risponde "Comando non disponibile in modalità anonima". Per usarli, disattiva
temporaneamente "Resta anonimo" nelle tue impostazioni da admin.

### Perché il bot rifiuta un comando su un messaggio di un canale?

Su Telegram si può scrivere in un gruppo "come canale" e gli admin anonimi scrivono "come
gruppo". In questi casi il bot non vede la persona vera, ma un account di servizio di
Telegram: un ban o un warn non avrebbero effetto sulla persona. Per questo il bot rifiuta il
comando. `/pin` invece funziona sempre.

### Il bot è stato riavviato: si perde qualcosa?

No. I captcha in corso, i ban ritardati e i periodi di prova vengono salvati e ripresi dopo
il riavvio. Lo slow mode si sblocca da solo anche se il bot è spento.

### Ho bannato la persona sbagliata

Usa `/unban` con il suo nome utente o id: potrà rientrare (dovrà rifare il captcha).

---

## 5. Elenco completo dei comandi

### Comandi per gli admin

| Comando | Come si usa |
|---|---|
| `/ban motivo` | in risposta a un messaggio dell'utente (motivo facoltativo) |
| `/ban user_id motivo` | messaggio normale (motivo facoltativo) |
| `/ban username motivo` | messaggio normale, con o senza @ (motivo facoltativo) [1] |
| `/ban @menzione motivo` | messaggio normale, utente scelto dal menu delle menzioni (motivo facoltativo) |
| `/unban` | in risposta a un messaggio dell'utente |
| `/unban user_id` | messaggio normale |
| `/unban username` | messaggio normale [1] |
| `/unban @menzione` | messaggio normale, utente scelto dal menu delle menzioni |
| `/kick motivo` | in risposta a un messaggio dell'utente (motivo facoltativo) |
| `/kick user_id motivo` | messaggio normale (motivo facoltativo) |
| `/kick username motivo` | messaggio normale (motivo facoltativo) [1] |
| `/kick @menzione motivo` | messaggio normale, utente scelto dal menu delle menzioni (motivo facoltativo) |
| `/autoban motivo` | in risposta a un messaggio: avvisa l'utente e lo banna dopo 60 secondi (motivo facoltativo) |
| `/autokick motivo` | in risposta a un messaggio: avvisa l'utente e lo rimuove dopo 60 secondi (motivo facoltativo) |
| `/warn motivo` | in risposta a un messaggio: aggiunge un warn, al terzo l'utente è bannato dopo 60 secondi (motivo facoltativo) |
| `/unwarn` | in risposta a un messaggio: toglie un warn |
| `/clearwarn` | in risposta a un messaggio: azzera i warn |
| `/warnlist` | utenti con warn in questo gruppo (file in chat privata) [2] |
| `/warnlist -all` | utenti con warn in tutti i gruppi (file in chat privata) [2] |
| `/mute` | in risposta a un messaggio: l'utente non può più scrivere, senza scadenza |
| `/unmute` | in risposta a un messaggio: l'utente può di nuovo scrivere |
| `/pin` | in risposta al messaggio da fissare |
| `/slow` | attiva lo slow mode con i valori predefiniti (3 messaggi, 30 secondi) [3] |
| `/slow attivo messaggi secondi` | imposta lo slow mode, es. `/slow 1 2 60` [3] |
| `/slow 0` | disattiva lo slow mode |
| `/slow -ls` | mostra le impostazioni dello slow mode |
| `/say testo` | il bot scrive il testo nel gruppo; in risposta a un messaggio, risponde a quel messaggio |
| `/log` | file di log attuale (file in chat privata) [2] |
| `/log -err` | solo avvisi ed errori del log attuale (file in chat privata) [2] |
| `/log -all` | tutti i file di log in un file .zip (in chat privata) [2] |

Note:

* [1] il nome utente funziona solo per chi il bot ha già visto scrivere o entrare in quel
  gruppo, e solo se è ancora il suo nome utente attuale. Per chi non ha un nome utente:
  rispondi a un suo messaggio, usa il suo id o sceglilo dal menu delle menzioni.
* [2] bisogna aver avviato almeno una volta la chat privata con il bot; non disponibile per
  gli admin anonimi.
* [3] `attivo`: 1 attiva, 0 disattiva; `messaggi`: messaggi consecutivi consentiti, da 1 a 5;
  `secondi`: durata del silenzio, da 10 a 300.
* I comandi in risposta a un messaggio (tutti tranne `/pin` e `/say`) non funzionano sui
  messaggi inviati a nome di un gruppo o di un canale.

### Comandi per tutti gli utenti

| Comando | Cosa fa |
|---|---|
| `/start` | breve presentazione del bot |
| `/help` | breve presentazione del bot |
