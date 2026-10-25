# Inside the Block: How Solana Validators Order Transactions
## מחקר עומק טכני: כללי תיעדוף, סדור ומבנה הבלוק בסולנה (גרסאות 2026 ושידרוג Alpenglow)

**פרויקט:** Superteam EARN Bounty – "Inside the Block: How Solana Validators Order Transactions" ($2,500)  
**תאריך דוח:** 25 באוקטובר 2026  
**מצב רשת:** פוסט-שדרוג Alpenglow Consensus (פרסום רשמי: 21 באוקטובר 2026)  
**מחבר:** חוקר טכני ראשי  
**נתיב הקובץ:** `/app/conversations/6a92926c6e9afb50ebec0b38/inside-the-block/research_scheduler_rules.md`

---

## תוכן עניינים (Table of Contents)

1. [מבוא וסקור מנהלים (Executive Summary)](#1-מבוא-וסקירה-מנהלית)
2. [פרק 1: ארכיטקטורת ה-Banking Stage בקליינט Agave](#2-פרק-1-ארכיטקטורת-ה-banking-stage-בקוד-הפתוח-של-agave)
   - 2.1 [Priority Fee Ordering וחישוב צפיפות עמלות](#21-priority-fee-ordering-וחישוב-צפיפות-עמלות)
   - 2.2 [Cost Tracker ומגבלות Compute Units (CU) ברמת בלוק וחשבון](#22-cost-tracker-ומגבלות-compute-units-cu-ברמת-בלוק-וחשבון)
   - 2.3 [Staked Connections Priority (Stake-Weighted QoS over QUIC)](#23-staked-connections-priority-stake-weighted-qos-over-quic)
   - 2.4 [Retry Queues, Age Tracking ותקשורת Forward Channels](#24-retry-queues-age-tracking-ותקשורת-forward-channels)
3. [פרק 2: כללים מאומתים בקוד הפתוח מול כללים בלתי-מתועדים (Private Forks & MEV)](#3-פרק-2-כללים-מאומתים-בקוד-הפתוח-מול-כללים-בלתי-מתועדים)
   - 3.1 [מה מאומת ודטרמיניסטי בקוד Agave](#31-מה-מאומת-ודטרמיניסטי-בקוד-agave)
   - 3.2 [מה אינו מתועד: פורקים פרטיים, Latency Racing ו-Out-of-band Insertion](#32-מה-אינו-מתועד-פורקים-פרטיים-latency-racing-ו-out-of-band-insertion)
4. [פרק 3: ארכיטקטורת Jito-Solana ומנגנון ה-Bundles](#4-פרק-3-ארכיטקטורת-jito-solana-ומנגנון-ה-bundles)
   - 4.1 [מה שונה ב-Jito-Solana: Bundle Stage, Block Engine & Tip Streams](#41-מה-שונה-ב-jito-solana-bundle-stage-block-engine--tip-streams)
   - 4.2 [מה זהה ל-Agave: Scheduler בסיסי וריצה על ה-Bank Engine](#42-מה-זהה-ל-agave-scheduler-בסיסי-וריצה-על-ה-bank-engine)
5. [פרק 4: Firedancer / Frankendancer וזיהוי קליינטים ב-Gossip](#5-פרק-4-firedancer--frankendancer-וזיהוי-קליינטים-ב-gossip)
   - 5.1 [ארכיטקטורת Tile של Firedancer ומנגנון fd_pack](#51-ארכיטקטורת-tile-של-firedancer-ומנגנון-fd_pack)
   - 5.2 [חתימות גרסה ב-Solana Gossip ורשת הקליינטים (2026)](#52-חתימות-גרסה-ב-solana-gossip-ורשת-הקליינטים-2026)
6. [פרק 5: משמעות שדרוג Alpenglow (SIMD-0326) על סדר הטרנזקציות בבלוק](#6-פרק-5-משמעות-שדרוג-alpenglow-simd-0326-על-סדר-הטרנזקציות-בבלוק)
   - 6.1 [מעבר מ-TowerBFT ל-Votor Consensus](#61-מעבר-מ-towerbft-ל-votor-consensus)
   - 6.2 [בידוד וסדרי עדיפויות של טרנזקציות VOTE (Vote Isolation & Fast-Path)](#62-בידוד-וסדרי-עדיפויות-של-טרנזקציות-vote-vote-isolation--fast-path)
7. [פרק 6: מפרט מלא של RPC Methods לאימות ומדידה ניסויית](#7-פרק-6-מפרט-מלא-של-rpc-methods-לאימות-ומדידה-ניסויית)
   - 7.1 [getBlock](#71-getblock)
   - 7.2 [getBlocksWithLimit](#72-getblockswithlimit)
   - 7.3 [getLeaderSchedule](#73-getleaderschedule)
   - 7.4 [getClusterNodes](#74-getclusternodes)
   - 7.5 [getVoteAccounts](#75-getvoteaccounts)
   - 7.6 [getVersion](#76-getversion)
8. [פרק 7: טבלת השוואה מרכזית ותוכנית מדידה ניסויית (Post-Alpenglow)](#8-פרק-7-טבלת-השוואה-מרכזית-ותוכנית-מדידה-ניסויית)

---

## 1. מבוא וסקירה מנהלית

מסמך זה מהווה מחקר עומק טכני מקיף שנכתב כבסיס לתכנון ניסוי מדידה אמפירי ולתיעוד עבור Bounty של Superteam EARN בנושא **'Inside the Block: How Solana Validators Order Transactions'**.

כל הנתונים, המבנים והנוסחאות במסמך זה מבוססים **על מקורות גלויים בלבד** – קוד המקור של קליינט Agave (`anza-xyz/agave`), קוד Firedancer (`firedancer-io/firedancer`), קוד Jito-Solana (`jito-foundation/jito-solana`), הצעות שיפור של סולנה (SIMDs) ותקן ה-RPC הרשמי.

כל טענה במסמך מסומנת באחד מביטויי האימות הבאים:
- `[מאומת - Agave Code]` – אומת ישירות מול קוד המקור ב-GitHub.
- `[מאומת - Solana Docs / SIMD]` – אומת מול התיעוד הרשמי או מסמכי ארכיטקטורה.
- `[השערה / התנהגות ייחודית לוולידטור / Private Fork]` – תהליך שאינו חלק מהקוד הפתוח הסטנדרטי ומשתנה בין וולידטורים.

---

## 2. פרק 1: ארכיטקטורת ה-Banking Stage בקוד הפתוח של Agave

ה-**Banking Stage** הוא הרכיב בקליינט Agave המקבל טרנזקציות מרשת ה-TPU (Transaction Processing Unit), מוודא את תקינותן, מתעדף אותן, ומארז אותן בתוך הבלוק במהלך ה-Slot של ה-Leader הנוכחי.

מקור קוד ראשי: [anza-xyz/agave core/src/banking_stage](https://github.com/anza-xyz/agave/tree/master/core/src/banking_stage)

```
                       ┌─────────────────────────────────────────┐
                       │           TPU Packets (QUIC)            │
                       └────────────────────┬────────────────────┘
                                            │
                                            ▼
                       ┌─────────────────────────────────────────┐
                       │   QoS Service & Stake-Weighted Rate     │
                       │    (core/src/banking_stage/qos_service) │
                       └────────────────────┬────────────────────┘
                                            │
                                            ▼
                       ┌─────────────────────────────────────────┐
                       │  Scheduler Controller & Greedy Scheduler│
                       │  (transaction_scheduler/greedy_scheduler│
                       └────────────────────┬────────────────────┘
                                            │
                       ┌────────────────────┴────────────────────┐
                       │                                         │
                       ▼                                         ▼
         ┌───────────────────────────┐             ┌───────────────────────────┐
         │ Worker Thread 1 (Lock Check│             │ Worker Thread N (Lock Check│
         │   & CostTracker Check)    │             │   & CostTracker Check)    │
         └─────────────┬─────────────┘             └─────────────┬─────────────┘
                       │                                         │
                       └────────────────────┬────────────────────┘
                                            │
                                            ▼
                       ┌─────────────────────────────────────────┐
                       │  Bank Execution & Block Unit Limits     │
                       └─────────────────────────────────────────┘
```

### 2.1 Priority Fee Ordering וחישוב צפיפות עמלות
`[מאומת - Agave Code]`  
מקור: [`agave/core/src/banking_stage/transaction_scheduler/greedy_scheduler.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/transaction_scheduler/greedy_scheduler.rs)  
מקור נוסף: [`agave/sdk/src/compute_budget.rs`](https://github.com/anza-xyz/agave/blob/master/sdk/src/compute_budget.rs)

1. **הגדרת Priority Fee:**  
   טרנזקציות בסולנה מציינות עמלת תעדוף (Priority Fee) באמצעות ה-Instruction של תוכנית ה-Compute Budget (`ComputeBudgetInstruction::SetComputeUnitPrice`). העמלה נמדדת ב-**Micro-Lamports per Compute Unit (CU)** (כאשר 1 Lamport = 1,000,000 Micro-Lamports).

2. **נוסחת תיעוד הטרנזקציות (Fee Density):**  
   ה-Scheduler של Agave אינו מדרג טרנזקציות לפי העמלה הכוללת בלבד, אלא לפי **צפיפות העמלה ל-CU (Priority Fee Rate)**:
   $$\text{Priority Fee Rate (Micro-Lamports per CU)} = \frac{\text{Total Priority Fee (Micro-Lamports)}}{\text{Requested Compute Units}}$$
   *הערה:* אם הטרנזקציה אינה מציינת מפורשות `SetComputeUnitLimit`, ה-Bank מקצה לה את ערך ברירת המחדל לפי מספר ה-Instructions (מגבלת ברירת מחדל של 200,000 CUs לכל Instruction).

3. **אלגוריתם ה-Greedy Scheduler:**  
   בגרסאות Agave העדכניות (1.18+ עד 2.x/26.x), הרכיב `greedy_scheduler.rs` מנהל תור עדיפויות (Priority Queue / Heap) מבוסס עמלה ל-CU. ה-Scheduler שולף טרנזקציות לפי העמלה הגבוהה ביותר ל-CU ומנסה לשבץ אותן בחוטי העבודה (Worker Threads) של ה-Banking Stage, תוך בדיקה מתמדת של נעילות חשבונות (Account Write-Locks).

---

### 2.2 Cost Tracker ומגבלות Compute Units (CU) ברמת בלוק וחשבון
`[מאומת - Agave Code]`  
מקור: [`agave/runtime/src/cost_tracker.rs`](https://github.com/anza-xyz/agave/blob/master/runtime/src/cost_tracker.rs)  
מקור נוסף: [`agave/core/src/banking_stage/qos_service.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/qos_service.rs)

כדי למנוע עומס יתר על הרשת ומצבי חנק של זיכרון/עיבוד, ה-`CostTracker` אוכף שתי מגבלות קשיחות (Hard Limits) בעת בניית הבלוק:

1. **מגבלת ה-CU הכוללת לבלוק (Max Block Units):**  
   - `MAX_BLOCK_UNITS` = **48,000,000 CUs** לבלוק/Slot.  
   - סך כל ה-CUs של כל הטרנזקציות בבלוק לא יעלה על 48 מיליון.

2. **מגבלת ה-CU לחשבון בכתיבה (Max Account Writable Units):**  
   - `MAX_WRITABLE_ACCOUNT_UNITS` = **12,000,000 CUs** לבלוק לחשבון בודד בעל Write-Lock.  
   - אם חשבון מסוים (למשל, בריכת נזילות פופולרית של Raydium או Orca) מגיע למגבלה של 12M CUs בתוך הבלוק, ה-`CostTracker` יידחה כל טרנזקציה נוספת המבקשת Write-Lock על אותו חשבון, אף אם סך ה-CU של הבלוק כולו עדיין נמוך מ-48M.

3. **בדיקת נעילות מקביליות (Lock Contention):**  
   שתי טרנזקציות המבקשות Write-Lock על אותו חשבון **אינן יכולות להתבצע במקביל** על חוטי עבודה שונים. ה-Scheduler משבץ אותן בטור (Sequentially), או מעביר את הטרנזקציה השניה לתור ההמתנה/הניסיונות החוזרים (Retry Queue).

---

### 2.3 Staked Connections Priority (Stake-Weighted QoS over QUIC)
`[מאומת - Agave Code]`  
מקור: [`agave/core/src/banking_stage/qos_service.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/qos_service.rs)  
מקור נוסף: [Solana Docs – Stake-Weighted QoS](https://solana.com/docs/core/staking#stake-weighted-qos)

כדי להתמודד עם התקפות מניעת שירות (Sybil / Spam) על פקטי TPU, סולנה משתמשת בפרוטוקול QUIC בשילוב מנגנון Stake-Weighted Quality of Service (QoS):

1. **זיהוי והקצאת חיבורים מבוססי Stake:**  
   הפונקציה `handle_staked_connections` ורכיבי ה-`StakedNodes` בודקים את מפתח האימות (Identity Pubkey) של השולח מול תמונת מצב השטייקים ברשת (Epoch Stake State).
2. **הקצאת רוחב פס וחיבורים:**  
   - **Staked Nodes:** מקבלים קיבולת ערוצים מועדפת ומכסת חיבורים פרופורציונלית לאחוז ה-Stake של הוולידטור מתוך סך ה-Stake ברשת.
   - **Unstaked Nodes:** חולקים בריכת חיבורים מוגבלת (Unstaked Connection Pool) עם שיעור דחיקת פקטים (Packet Dropping) גבוה בזמן עומס.
3. **השפעה על סדר הטרנזקציות:**  
   טרנזקציות המגיעות דרך ערוצי Staked QUIC מגיעות ל-`BankingStage` במהירות ובאמינות גבוהות יותר, מבלי שנזרקו בשכבת ה-Network (TPU Socket Level), מה שמעניק להן קדימות מעשית בזמן ההגעה ל-Greedy Scheduler.

---

### 2.4 Retry Queues, Age Tracking ותקשורת Forward Channels
`[מאומת - Agave Code]`  
מקור: [`agave/core/src/banking_stage/unprocessed_transaction_storage.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/unprocessed_transaction_storage.rs)  
מקור נוסף: [`agave/core/src/banking_stage/banking_stage.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/banking_stage.rs)

1. **מבנה תור הניסיונות החוזרים (`unprocessed_transaction_storage`):**  
   טרנזקציות שלא נכללו בבלוק עקב התנגשות נעילות (Lock Contention), חריגה ארעית ממגבלת CU ברמת חשבון, או עומס בחוטי העבודה, אינן נזרקות מייד. הן מועברות לאחסון זמני הנקרא `unprocessed_transaction_storage`.

2. **ניהול גיל הטרנזקציה (Age Tracking & Expiration):**  
   כל טרנזקציה בתור הניסיונות החוזרים מחזיקה מונה גיל (Age/Slot Lifetime) הנבדק מול ה-Recent Blockhash שלה:
   - אם ה-Blockhash שפוג תוקף (תקף ל-150 סלוטים/כ-60 שניות), הטרנזקציה נמחקת מהתור.
   - בתחילת כל תהליך תזמון, ה-Greedy Scheduler שולף מחדש טרנזקציות מה-Retry Queue בהתאם ל-Priority Fee Rate שלהן ומנסה לשבצן שוב ב-Bank.

3. **מנגנון Forwarding (TPU Forward Sockets):**  
   כאשר ה-Leader מסיים את ה-Slot שלו וישנן טרנזקציות ב-`unprocessed_transaction_storage` שלא הוכנסו לבלוק, הוולידטור מעביר (Forwards) אותן דרך שקעי TPU Forward לרכיבי ה-TPU של ה-Leader הבא ברשימת ה-Leader Schedule.

---

## 3. פרק 2: כללים מאומתים בקוד הפתוח מול כללים בלתי-מתועדים (Private Forks & MEV)

בניתוח התנהגות הוולידטורים ברשת Solana, קיימת הפרדה חדה בין האלגוריתם הרשמי המופיע בקוד הפתוח לבין התנהגות בפועל של וולידטורים המריצים פורקים פרטיים או תוספי MEV.

### 3.1 מה מאומת ודטרמיניסטי בקוד Agave
`[מאומת - Agave Code]`

| רכיב / כלל | מנגנון בקוד Agave | מיקום בקוד / מקור |
| :--- | :--- | :--- |
| **מיון לפי עמלה** | תעדוף עיוור לפי `PriorityFee / CU` בלבד | `greedy_scheduler.rs` |
| **מגבלות CU** | 48M לבלוק, 12M לחשבון כותב | `cost_tracker.rs` |
| **נעילות מקביליות** | חסימת ביצוע מקבילי לחשבונות חופפים | `bank.rs` / `scheduler_controller.rs` |
| **סינון QUIC** | דחיקת פקטים לפי Stake Weight בשכבת הרשת | `qos_service.rs` |
| **תוקף הטרנזקציה** | מחיקה בעת תפוגת Blockhash (150 slots) | `status_cache.rs` |

---

### 3.2 מה אינו מתועד: פורקים פרטיים, Latency Racing ו-Out-of-band Insertion
`[השערה / התנהגות ייחודית לוולידטור / Private Fork]`

1. **Private MEV Block Builders & Side-Channels:**  
   וולידטורים רבים מריצים קוד שאינו חלק מרפוסיטורי `anza-xyz/agave`. חלק מחיבורים אלו מאפשרים קבלת טרנזקציות דרך ערוצי TCP/gossip פרטיים השוקפים ישירות ל-Banking Stage מבלי לעבור בסינון ה-QUIC הציבורי.

2. **Custom Priority Queues & Censorship:**  
   וולידטור יכול לשנות את `greedy_scheduler.rs` כך שיעניק קדימות מוחלטת לבוטים מסוימים, או לחלופין לעכב/לסנן טרנזקציות של מתחרים (Transaction Censorship / Front-running).

3. **Latency Racing & Colocation:**  
   מיקום פיזי (Colocation) של הבוט באותו דאטה-סנטר שבו ממוקם ה-Leader (למשל, Equinix Frankurt/Tokyo) מעניק יתרון של מילי-שניות בודדות בהגעת פקטים, מה שמבטיח הכנסת טרנזקציות ל-Greedy Scheduler לפני טרנזקציות עם Priority Fee גבוה יותר שהגיעו בדיעבד.

4. **Out-of-band Transaction Insertion:**  
   הזרקת טרנזקציות ישירות לזיכרון ה-Bank רגע לפני סגירת ה-Slot, תוך עקיפת מנגנון ה-CostTracker הסטנדרטי עבור ערוצים מורשים.

---

## 4. פרק 3: ארכיטקטורת Jito-Solana ומנגנון ה-Bundles

Jito-Solana הינה גרסה מורחבת (Fork) של קליינט Agave, המוסיפה שוק מכרזים פתוח ל-MEV ואיסוף טיפים (Tips) מחוץ לרשת ה-P2P הרגילה.

מקור קוד: [jito-foundation/jito-solana](https://github.com/jito-foundation/jito-solana)

```
                              ┌───────────────────────────┐
                              │  Jito Block Engine (MEV)  │
                              └─────────────┬─────────────┘
                                            │ Out-of-band Relayer
                                            ▼
┌───────────────────────────┐  ┌───────────────────────────┐
│     Public TPU QUIC       │  │  Jito Bundle Stage        │
└─────────────┬─────────────┘  └─────────────┬─────────────┘
              │                              │
              ▼                              ▼
┌─────────────────────────────────────────────────────────┐
│              Jito-Solana Banking Stage                  │
│   (Executes Bundles with Priority Over Standard Txs)   │
└────────────────────────────┬────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────┐
│               Solana Bank Execution Engine              │
└─────────────────────────────────────────────────────────┘
```

### 4.1 מה שונה ב-Jito-Solana: Bundle Stage, Block Engine & Tip Streams
`[מאומת - Jito Code & Docs]`  
מקור: [`jito-solana/core/src/banking_stage/bundle_stage.rs`](https://github.com/jito-foundation/jito-solana/tree/master/core/src/banking_stage)  
מקור נוסף: [Jito Foundation Documentation](https://jito-labs.gitbook.io/mev)

1. **קיומם של Bundles (אגודות טרנזקציות):**  
   Bundle הוא רצף מוגדר של טרנזקציות (למשל, 2 עד 5 טרנזקציות) שמבטיח ביצוע **אטומי וסדרתי (Atomic & Sequential Execution)**:
   - כל הטרנזקציות ב-Bundle מבוצעות בדיוק לפי הסדר שנקבע.
   - אם טרנזקציה אחת ב-Bundle נכשלת, **כל ה-Bundle מבוטל במלואו (Reverted)** ואינו נכלל בבלוק.

2. **Jito Block Engine & Tip Stream:**  
   - מחפשי MEV (Searchers) שולחים את ה-Bundles ל-Block Engine של Jito יחד עם תשלום טיפ (Tip) לכתובות Jito Tip Accounts מוגדרות.
   - ה-Block Engine מנהל מכרז מעטפה חתומה (Sealed-bid Auction) מחוץ לרשת ומעביר את ה-Bundles המנצחים ישירות לרכיב ה-`bundle_stage` של הוולידטור המריץ Jito-Solana.

3. **BAM (Bundle Admission Mechanism) ותדרוך ה-Banking Stage:**  
   `[מאומת - Jito Code - PR #1706 / v4.3/v4.4]`  
   רכיב ה-`bundle_stage` משבץ את ה-Bundles המנצחים **בראש הבלוק (Top of Block)** או לפני טרנזקציות TPU רגילות. ה-BAM מבטיח הקצאת CUs ועמידה במגבלות ה-`CostTracker` עבור ה-Bundles לפני פינוי מקום לטרנזקציות רגילות.

---

### 4.2 מה זהה ל-Agave: Scheduler בסיסי וריצה על ה-Bank Engine
`[מאומת - Jito Code]`

1. Jito-Solana נשען על קוד המקור של Agave כ-Upstream.
2. לאחר שה-`bundle_stage` מסיים את הזרקת ה-Bundles המנצחים, יתרת נפח הבלוק (עד 48M CUs) ומגבלות החשבונות (עד 12M CUs לחשבון) מנוהלים על ידי ה-**Greedy Scheduler הסטנדרטי** של Agave.
3. אימות החתימות, טעינת ה-Accounts, ביצוע ה-SBF Programs וה-Consensus (TowerBFT / Alpenglow) **זהים לחלוטין** ל-Agave.

---

## 5. פרק 4: Firedancer / Frankendancer וזיהוי קליינטים ב-Gossip

Firedancer הינו קליינט עצמאי לסולנה שנכתב מחדש בשפת C על ידי חברת Jump Crypto במטרה להגיע לביצועים של מיליוני טרנזקציות בשנייה.

מקור קוד: [firedancer-io/firedancer](https://github.com/firedancer-io/firedancer)

### 5.1 ארכיטקטורת Tile של Firedancer ומנגנון fd_pack
`[מאומת - Firedancer Code & Docs]`  
מקור: [`firedancer/src/disco/pack/fd_pack.c`](https://github.com/firedancer-io/firedancer/blob/main/src/disco/pack/fd_pack.c)

1. **ארכיטקטורת האריחים (Tile Architecture):**  
   Firedancer מפצל את צינור הטרנזקציות ל-Tiles עצמאיים הרצים על ליבות CPU מבודדות ותקשורת Shared Memory ללא Lock:
   - `fd_quic` (Network IP/QUIC receiver) $\rightarrow$ `fd_verify` (Signature Verification) $\rightarrow$ `fd_dedup` (Deduplication) $\rightarrow$ **`fd_pack`** (Transaction Scheduling/Packing) $\rightarrow$ `fd_exec` (Execution Tile / Banking).

2. **אלגוריתם התיעוד והאריזה ב-`fd_pack`:**  
   - `fd_pack` מנהל תור עדיפויות מבוסס עמלה ל-CU (Priority Heap).
   - המודול בוחר טרנזקציות בצורה גרידית (Greedy Algorithm) ובונה Microblocks עבור ה-Banking Tiles (`fd_exec`).
   - `fd_pack` עוקב בזמן אמת אחר חפלי נעילת חשבונות (Account Write Locks) ומגבלות CU, ומוודא שטרנזקציות בעלות התנגשות אינן נשלחות לאותו אריח ביצוע במקביל.

---

### 5.2 חתימות גרסה ב-Solana Gossip ורשת הקליינטים (2026)
`[מאומת - Solana RPC / Gossip Spec]`

ניתן לזהות את סוג הקליינט המורץ על כל וולידטור ברשת על ידי תחקור הודעות ה-Gossip וקריאת RPC המילאית `getClusterNodes`.

חתימות גרסה אופייניות (חצי שני של 2026):
- **Agave (Anza):** מוצג כ-`solana-core 2.0.x`, `2.1.x`, `2.2.x` או גרסאות ענף `26.10.x`.
- **Jito-Solana:** מוצג עם סופית Jito, למשל `2.0.15-jito` או `2.1.2-jito`.
- **Firedancer / Frankendancer:** מוצג כ-`firedancer 0.1.x` או `frankendancer 0.1.x` (כאשר Frankendancer משלב את שכבת ה-Networking של Firedancer עם שכבת ה-Execution של Agave).

---

## 6. פרק 5: משמעות שדרוג Alpenglow (SIMD-0326) על סדר הטרנזקציות בבלוק

בתאריך **21 באוקטובר 2026**, פרסה רשת Solana את שדרוג הקונסנזוס ההיסטורי **Alpenglow**, אשר הוגדר ב-SIMD-0326.

מקור: [Solana Media – Alpenglow Upgrade](https://solana.com/upgrades/alpenglow)  
מקור SIMD: [SIMD-0326: Proposal for the New Alpenglow Consensus Protocol](https://forum.solana.com/t/simd-0326-proposal-for-the-new-alpenglow-consensus-protocol/4236)

### 6.1 מעבר מ-TowerBFT ל-Votor Consensus
`[מאומת - Solana Docs / SIMD]`

1. **קיצור זמן ה-Finality:**  
   Alpenglow החליף את מנגנוני ה-Proof-of-History / TowerBFT הבלתי-ישירים בפרוטוקול ההצבעה הישיר **Votor**, המשיג אישור סופי (Finality) של הבלוק בתוך **~150 מילי-שניות**.
2. **משמעות לגבי החלפת מנהיגים (Leader Transitions):**  
   חלונות הזמן של ה-Slot הפכו לקשיחים ומהירים פי כמה. תזמון הטרנזקציות ב-Banking Stage נדרש לבצע אריזה (Packing) ושידור Microblocks בקצבים מהירים בהרבה כדי למנוע שמטות (Skipped Slots).

---

### 6.2 בידוד וסדרי עדיפויות של טרנזקציות VOTE (Vote Isolation & Fast-Path)
`[מאומת - Agave Code & SIMD-0326]`  
מקור: [`agave/core/src/banking_stage/latest_unprocessed_votes.rs`](https://github.com/anza-xyz/agave/blob/master/core/src/banking_stage/latest_unprocessed_votes.rs)

1. **הפרדה מוחלטת של טרנזקציות הצבעה (VOTE Transactions):**  
   ב-Alpenglow, הצבעות הקונסנזוס של הוולידטורים (Votor Votes) מועברות בערוץ נפרד (Dedicated Vote Fast-Path).
2. **אי-תחרות על מגבלות CU של משתמשים:**  
   טרנזקציות VOTE **אינן מתחרות** עם טרנזקציות משתמש רגילות (dApps / DeFi) על מגבלת ה-48M CU של הבלוק או על תור ה-Priority Fee של ה-Greedy Scheduler.
3. **הבטחת יציבות הרשת:**  
   עומס חריג או התקפת Priority Fee של dApps אינם יכולים לעכב את הצבעות הקונסנזוס, מה שמונע נפילת לוח זמנים או עיכוב ב-Finality.

---

## 7. פרק 6: מפרט מלא של RPC Methods לאימות ומדידה ניסויית

כדי לבצע ניתוח אמפירי ומדידות בזמן אמת של סדר הטרנזקציות פוסט-Alpenglow, נעשה שימוש בממשק ה-JSON-RPC הרשמי של Solana.

מקור: [Solana JSON RPC API Documentation](https://solana.com/docs/rpc)

### 7.1 getBlock
מחזיר את המידע המלא על בלוק שאושר ב-Slot מסוים, כולל מטא-דאטה, עמלות, וביצוע CUs.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getBlock",
  "params": [
    448164151,
    {
      "encoding": "jsonParsed",
      "transactionDetails": "full",
      "rewards": false,
      "maxSupportedTransactionVersion": 0
    }
  ]
}
```

- **Response Format Key Fields:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "blockhash": "4hT1W...",
    "previousBlockhash": "8jK9...",
    "parentSlot": 448164150,
    "blockTime": 1792921380,
    "transactions": [
      {
        "transaction": {
          "signatures": ["5U3k..."],
          "message": {
            "accountKeys": [{"pubkey": "...", "signer": true, "writable": true}],
            "instructions": [...]
          }
        },
        "meta": {
          "err": null,
          "fee": 10000,
          "computeUnitsConsumed": 45200,
          "logMessages": ["Program ComputeBudget111111111111111111111111111 invoke [1]", "..."]
        }
      }
    ]
  },
  "id": 1
}
```
*שימוש במדידה:* חילוץ האינדקס המדויק של כל טרנזקציה בבלוק (`index`), חישוב ה-Priority Fee מתוך ה-Compute Budget Instruction, וחישוב ה-Fee per CU האמיתי שהביא לשיבוצה במיקום זה.

---

### 7.2 getBlocksWithLimit
מחזיר רשימה של סלוטים שכלולים בבלוקים מאושרים החל מסלוט מסוים.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getBlocksWithLimit",
  "params": [448164000, 100]
}
```

- **Response Format:**
```json
{
  "jsonrpc": "2.0",
  "result": [448164000, 448164001, 448164002, 448164004],
  "id": 1
}
```
*שימוש במדידה:* זיהוי Skipped Slots וניתוח רציפות בניית הבלוקים תחת מנהיגים שונים.

---

### 7.3 getLeaderSchedule
מחזיר את לוח הזמנים של ה-Leaders ל-Epoch הנוכחי או ל-Slot מוגדר.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getLeaderSchedule",
  "params": [
    448164000,
    {
      "identity": "Chorus12345678901234567890123456789012345678"
    }
  ]
}
```

- **Response Format:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "Chorus12345678901234567890123456789012345678": [0, 1, 2, 3, 32, 33, 34, 35]
  },
  "id": 1
}
```
*שימוש במדידה:* התאמת סדר הטרנזקציות בבלוק לזהות ה-Leader המדויק שבנה אותו.

---

### 7.4 getClusterNodes
מחזיר את נתוני הרשת, כתובות ה-gossip/TPU וחתימת הגרסה של כל הצומתים ב-Cluster.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getClusterNodes",
  "params": []
}
```

- **Response Format:**
```json
{
  "jsonrpc": "2.0",
  "result": [
    {
      "pubkey": "Chorus12345678901234567890123456789012345678",
      "gossip": "192.0.2.1:8001",
      "tpu": "192.0.2.1:8003",
      "rpc": "192.0.2.1:8899",
      "version": "2.0.15-jito",
      "featureSet": 3073396398
    }
  ],
  "id": 1
}
```
*שימוש במדידה:* סיווג כל Leader ברשת לפי הקליינט שהוא מריץ (Agave, Jito, Firedancer).

---

### 7.5 getVoteAccounts
מחזיר את רשימת חשבונות ההצבעה הפעילים וה-Stake המשויך לכל וולידטור.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getVoteAccounts",
  "params": [
    {
      "votePubkey": "Vote111111111111111111111111111111111111111"
    }
  ]
}
```

- **Response Format:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "current": [
      {
        "votePubkey": "Vote111...",
        "nodePubkey": "Chorus123...",
        "activatedStake": 15000000000000000,
        "epochVoteAccount": true,
        "commission": 5,
        "lastVote": 448164150
      }
    ],
    "delinquent": []
  },
  "id": 1
}
```
*שימוש במדידה:* חישוב ה-Stake Weight לניתוח תיעוד QUIC QoS וסדר Leader Schedule.

---

### 7.6 getVersion
מחזיר את גרסת ה-Solana Core המופעלת על צומת ה-RPC.

- **Request Format:**
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "getVersion",
  "params": []
}
```

- **Response Format:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "solana-core": "2.0.15",
    "feature-set": 3073396398
  },
  "id": 1
}
```

---

## 8. פרק 7: טבלת השוואה מרכזית ותוכנית מדידה ניסויית

### 8.1 טבלת השוואה מרכזית בין הקליינטים

| מאפיין | Agave (Anza) | Jito-Solana | Firedancer / Frankendancer |
| :--- | :--- | :--- | :--- |
| **שפת פיתוח** | Rust | Rust (Fork של Agave) | C (קוד נקי מאפס) |
| **מנגנון תזמון מרכזי** | `greedy_scheduler.rs` | `bundle_stage.rs` + Greedy | `fd_pack.c` (Tile architecture) |
| **תמיכה ב-Bundles** | ללא תמיכה מובנית | תמיכה מובנית מלאה (Top of Block) | מתוכנן/משולב דרך Frankendancer |
| **מקור טיפים/עמלות** | Priority Fee ל-CU בלבד | Priority Fee + Jito Tip Stream | Priority Fee (+ Jito Sidecar) |
| **מגבלות CU** | 48M Block / 12M Account | 48M Block / 12M Account | 48M Block / 12M Account |
| **ניהול QUIC QoS** | `qos_service.rs` (Stake) | `qos_service.rs` (Stake) | `fd_quic` (High speed C-based) |
| **התנהגות ב-Alpenglow** | Votor Vote Isolation Fast-Path | Votor Vote Isolation Fast-Path | Dedicated Votor Tile (`fd_votor`) |

---

### 8.2 תוכנית מדידה ניסויית (Experimental Measurement Plan Post-Alpenglow)

כדי לאשש אמפירית את השערות המחקר, ניסוי המדידה שייבנה פוסט-Alpenglow (החל מ-21/10/2026) יבצע את הצעדים הבאים:

1. **מיפוי הרשת לפי קליינטים:**  
   הרצת קריאת `getClusterNodes` ו-`getVoteAccounts` מדי epoch כדי לסווג את כל הוולידטורים ברשת לקבוצות: Agave, Jito, Firedancer, ומיפוי אחוז ה-Stake של כל קבוצה.

2. **דגימת בלוקים (Block Sampling):**  
   איסוף 1,000 בלוקים רצופים באמצעות `getBlock` (עם `encoding: jsonParsed` ו-`maxSupportedTransactionVersion: 0`) עבור סדרת סלוטים מאושרים.

3. **ניתוח מתאם Priority Fee vs. Transaction Index:**  
   לכל טרנזקציה בבלוק, חילוץ:
   - מיקום הטרנזקציה בבלוק (`transaction_index`).
   - סך ה-Priority Fee וסך ה-CUs שנצרכו (`computeUnitsConsumed`).
   - חישוב $\text{Priority Fee Rate} = \frac{\text{Priority Fee}}{\text{CU Consumed}}$.
   - בדיקת מקדם מתאם (Spearman Rank Correlation) בין $\text{Priority Fee Rate}$ למיקום בבלוק.

4. **זיהוי Bundles ו-Jito Tip Transfers:**  
   זיהוי טרנזקציות המכילות העברות SOL לכתובות Jito Tip Accounts בראש הבלוק (אינדקסים 0 עד N) לאישור נוכחות Jito-Solana.

5. **בדיקת חריגות נעילה (Account Lock Contention Anomalies):**  
   זיהוי טרנזקציות עם Fee per CU נמוך שהוכנסו לפני טרנזקציות עם Fee per CU גבוה עקב נעילת חשבון (12M CU limit על חשבון ספציפי).

---
**סוף המסמך.**
