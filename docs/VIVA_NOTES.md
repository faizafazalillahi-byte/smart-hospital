# Viva ke liye notes

Har jawab chhota rakha hai. Apni zubaan me samajh kar bolein, rattu na lagayein. Jis hissay ka code aap ne khud chala kar dekha, usi par zyada bharosa se bolein.

## Project

**Ye project kya hai aur purane token system se behtar kaise hai?**
Online token (ghar se), live queue position, AI se waiting time ka andaza, aur emergency patient ko AI triage se aage laana. Purane system me sab FCFS hota hai aur emergency aur aam patient me farq nahi.

**Scope kya hai?** Ek hospital ka OPD: token, queue, triage. Billing aur multi-hospital scope se bahar (Future Work).

## Technology

**React/FastAPI/PostgreSQL kyun?** React me dashboards aasan, FastAPI me AI aur backend ek hi language (Python), Swagger docs khud banti hain, PostgreSQL strict aur standard relational database hai.

**REST aur WebSocket me farq?** REST me browser sawal poochta hai, server jawab deta hai. WebSocket me connection khula rehta hai aur server khud paigham bhej sakta hai. Hum ne live queue ke liye WebSocket aur baqi sab ke liye REST rakha.

**WebSocket se patient ka data kyun nahi bhejte?** Sirf "queue badli" ka paigham jata hai. Browser REST se data leta hai, jahan login aur role check hota hai. Isse privacy mehfooz rehti hai.

**ORM kya hai?** SQLAlchemy Python classes ko tables banata hai, SQL likhe baghair data save/read hota hai.

## Security

**Password kaise save hota hai?** bcrypt hash, plain text kabhi nahi. Login par hash match hota hai.

**JWT kya hai?** Login ke baad server ek token deta hai (user id, role, expiry). Browser har request me bhejta hai. Server token verify karke user pehchanta hai.

**Role-based access?** Har protected API par `require_roles`. Maslan sirf admin staff bana sakta hai, patient doosre ka token cancel nahi kar sakta, doctor sirf apni queue chalata hai. Patient register karte waqt role fix `patient` hai.

## Database aur logic

**Do log ek saath token lein to?** Booking me doctor ki row lock hoti hai (`with_for_update`), is liye token numbers takrate nahi.

**Queue ki tarteeb kya hai?** Critical, phir High (token ke hisab se), phir Medium/Low ek score se (`priority x 10 + token`). Is se Low patient bhooka nahi marta (aging).

**`call-next` aur position 1 same kyun hain?** Dono ek hi `sort_key` function use karte hain.

## AI: Wait-time

**Kya predict karta hai?** Patient ko kitne minute baad bulaya jayega. Output andaza (median) + 10%-90% range.

**Behtari kitni hai?** MAE 5.83 minute vs purana formula 6.55 (lagbhag 11% kam). Random consultation waqt ki wajah se koi model bohat zyada behtar nahi ho sakta, is liye range bhi dete hain.

**Random split kyun nahi?** Ek hi din ke rows aapas me jure hote hain, random split me test ki jhalak train me chali jati (leakage). Hum ne din ke hisab se split kiya.

**Median kyun?** Wait ka distribution ek taraf lamba hai (kuch bure dino me bohat zyada), median aam patient ke liye behtar hai.

**Model fail ho jaye to?** Formula par wapas, system band nahi hota.

**Kamzori?** 11+ patients wali lambi queue me model formula se behtar nahi (data kam). Training FCFS data par hui thi.

## AI: Triage

**Kya predict karta hai?** Umar, vitals aur alamaat se priority: Critical, High, Medium, Low.

**Accuracy kam kyun (64%) jab argmax me 76% thi?** Hum ne jaan boojh kar accuracy se zyada Critical ki recall (65% se 86%) rakhi. Critical ko Low kehna bohat bura hai, isliye har ghalti ki qeemat alag rakhi (cost matrix) aur kam se kam nuqsan wali priority chuni.

**Cost-sensitive faisla kya hai?** Model har class ka probability deta hai. Hum "sab se zyada probability" nahi, balkay wo priority chunte hain jis ka expected nuqsan sab se kam ho. Kam urgent samajhna mehnga, zyada urgent samajhna sasta.

**Safety rules kyun, jab model hai?** Model ghalti ya kharab ho sakta hai. Rules (jaise oxygen 85% se kam) ye yaqeeni banate hain ke saaf kharab patient kabhi Medium/Low na rahe. Test me: sab se khatarnak ghalti 2.74% se 1.50%; agar model kharab ho jaye to 50.9% se sirf 3.0%.

**Rules se accuracy barhi?** Nahi, is synthetic data par over-triage thora barha. Unka kaam safety net hai. Ye imaandari se report me likhein.

**Precision sirf 47% kyun?** Hum recall ko tarjeeh dete hain. Critical ke aadhe alarm asal me High patients ke hain; staff review karta hai aur override kar sakta hai.

**AI ghalat kare to?** (1) safety rules, (2) staff ka override wajah ke saath, (3) audit log, (4) AI sirf madadgar hai, final faisla doctor/nurse ka.

**Data asli hai?** Nahi, synthetic (privacy). Isliye model clinically validate nahi hua, aur asli data par dobara validate karna zaroori hai. Report me clearly likha hai.

**Bias ka khatra?** Asli data me kuch groups (umar, gender) ke saath bias ho sakta hai. Hum ne bachon aur buzurgon ke liye alag distribution rakhi, lekin asli data par fairness check Future Work hai.

## Testing

**Kaise test kiya?** 35 automatic tests (pytest): login/roles, booking rules, queue, triage, WebSocket, AI fallback. PostgreSQL par bhi chalaye. Browser me poore user flows (Playwright) bhi chalaye. Tests asli database ko nahi chhute.

## Hadood aur Future Work

- Dono AI models synthetic data par.
- Live updates ek server process me (zyada servers ke liye Redis).
- Check-in waqt save nahi hota (asli data par wait-time model ke liye zaroori).
- Admin dashboard, bed/room allocation, notifications, simulation (FCFS vs AI), deployment baqi hain.
- Mobile app, multi-hospital, wearable vitals, voice check-in.
