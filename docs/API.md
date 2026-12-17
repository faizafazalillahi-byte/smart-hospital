# API ki list

Ye file `python generate_api_docs.py` se khud banti hai. Live test ke liye server chala kar `http://127.0.0.1:8000/docs` (Swagger) kholein.

WebSocket: `ws://127.0.0.1:8000/ws/queue` (queue/doctor badalne par `{"event": ..., "doctor_id": ...}` bhejta hai).


## -

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/` | public (bina login) |  |

## Admin

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/admin/doctors` | admin | Doctor ka login account aur doctor profile ek saath. Kuch bhi ghalat ho to dono me se kuch nahi banta. |
| GET | `/admin/patients` | admin | Apne hospital me aane wale patients (jinke kabhi tokens bane). Platform ka data nahi. |
| GET | `/admin/users` | admin | Apne hospital ke saare staff ki list. |
| POST | `/admin/users` | admin | Hospital admin apne hospital ke liye doctor / reception / admin ka account banata hai. |

## Analytics

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/analytics/export.csv` | admin | Admin ke hospital ke tokens ki CSV (queue aur patient-flow report). Sirf apne hospital ka data. |
| GET | `/analytics/overview` | admin | Admin dashboard ke liye sab kuch: aaj ke numbers, pichle din, busy ghante, doctors ki masroofiyat, triage, resources. |

## Appointments

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/appointments` | doctor, reception, admin | Staff ke liye tokens ki list (default: aaj). Doctor sirf apne patients dekhta hai. |
| POST | `/appointments` | patient | Patient ghar se doctor ka token book karta hai. |
| GET | `/appointments/my` | patient | Patient ke apne saare tokens (naye pehle). |
| POST | `/appointments/walkin` | reception, admin | Reception walk-in patient ka token aaj ke liye banati hai. |
| POST | `/appointments/{appointment_id}/cancel` | koi bhi login user | Patient apna token cancel kar sakta hai; reception/admin kisi ka bhi. |

## Auth

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/auth/login` | public (bina login) | Login. Form me 'username' field me email likhein. |
| GET | `/auth/me` | koi bhi login user | Abhi login user kaun hai. |
| POST | `/auth/register` | public (bina login) | Naya patient account (User + Patient profile). |

## Departments

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/departments` | public (bina login) | Departments (public). Hospital dein to sirf us hospital ke. |
| POST | `/departments` | admin, super_admin |  |
| DELETE | `/departments/{department_id}` | super_admin | Sirf platform admin: sirf tab jab koi doctor is department me na ho. |
| PATCH | `/departments/{department_id}` | super_admin | Sirf platform admin: naam badalna (sab hospitals par asar karta hai). |

## Doctors

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/doctors` | public (bina login) | Doctors ki list, timing ke saath (public). ?hospital_id= aur ?department_id= se filter. |
| POST | `/doctors` | admin | Admin kisi 'doctor' role wale user ka doctor profile banata hai. |
| GET | `/doctors/me/profile` | doctor | Login doctor ka apna profile. |
| DELETE | `/doctors/schedules/{schedule_id}` | admin, doctor |  |
| GET | `/doctors/{doctor_id}` | public (bina login) |  |
| PATCH | `/doctors/{doctor_id}` | admin | Admin doctor ka department, room ya average consult time badalta hai (sirf apne hospital ke doctor ka). |
| PATCH | `/doctors/{doctor_id}/availability` | admin, doctor | Doctor available / chutti par (on-off). |
| DELETE | `/doctors/{doctor_id}/notice` | doctor, reception, admin |  |
| POST | `/doctors/{doctor_id}/notice` | doctor, reception, admin | Delay ya emergency bataein: queue ke patients ko notification jati hai. |
| POST | `/doctors/{doctor_id}/schedules` | admin, doctor |  |
| GET | `/doctors/{doctor_id}/slots` | public (bina login) | Kisi date par doctor ki availability: timing, total tokens, booked, remaining. |

## Feedback

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/feedback` | patient | Patient apne mukammal (completed) token par sirf ek baar feedback de sakta hai. |
| GET | `/feedback/doctor/{doctor_id}` | public (bina login) | Public: kisi doctor ki average rating aur kitne feedback. |
| GET | `/feedback/summary` | admin | Hospital admin: apne hospital ke doctors ki rating aur kuch taaza comments. |

## Hospitals

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/hospitals` | public (bina login) | Active hospitals (public): patient pehle hospital chunta hai. |
| POST | `/hospitals` | super_admin |  |
| GET | `/hospitals/manage` | super_admin | Platform admin ke liye saare hospitals (band wale bhi). |
| GET | `/hospitals/overview` | super_admin | Har hospital ka khulasa: doctors, staff, beds, aaj ke tokens. |
| PATCH | `/hospitals/{hospital_id}` | super_admin | Naam, shehr, pata, phone badalna, ya hospital band/chalu karna (band hospital me booking nahi hoti). |
| POST | `/hospitals/{hospital_id}/admins` | super_admin | Platform admin is hospital ke liye admin ka account banata hai. |

## Notifications

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/notifications` | koi bhi login user | Naye pehle, 40 tak. |
| POST | `/notifications/read-all` | koi bhi login user |  |
| GET | `/notifications/unread-count` | koi bhi login user |  |

## Patients

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/patients/me` | patient |  |
| PATCH | `/patients/me` | patient | Patient apna naam, umar, gender aur phone badal sakta hai. Email aur password yahan nahi badalte. |

## Queue

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/queue/call-next` | doctor | Doctor 'Next patient' dabata hai: agla patient consultation me chala jata hai. |
| GET | `/queue/doctor/{doctor_id}` | public (bina login) | Public: kis ka token chal raha hai, kitne waiting hain, naye patient ko kitna wait (bina patient ke naam). |
| GET | `/queue/doctor/{doctor_id}/entries` | reception, admin | Reception/Admin: kisi bhi doctor ki aaj ki poori queue (naam ke saath). |
| GET | `/queue/my-status` | patient | Patient apne aaj ke token ki position aur estimated wait dekhta hai. |
| GET | `/queue/suggest-doctor` | reception, admin | Aaj kaun sa doctor sab se kam intezar karwaye ga (greedy): jo available hain unko wait ke hisab se tarteeb. |
| GET | `/queue/today` | doctor | Doctor ki aaj ki poori queue (order me). |
| POST | `/queue/{appointment_id}/complete` | doctor | Doctor consultation khatam karta hai. |
| POST | `/queue/{appointment_id}/late` | patient | Patient bata sakta hai ke wo itni minute der se aayega. Staff ko notification jati hai. |
| POST | `/queue/{appointment_id}/no-show` | doctor, reception, admin | Patient bulane par nahi aaya: 'no_show' mark karein, queue aage chalti hai. |

## Resources

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/resources` | admin, reception, doctor | Apne hospital ke rooms aur beds (bed par kaun hai, room kis doctor ka hai, sab ke saath). |
| POST | `/resources` | admin |  |
| GET | `/resources/suggest-bed` | admin, reception, doctor | Pehla khali bed (emergency patient ko foran bed dene ke liye). |
| DELETE | `/resources/{resource_id}` | admin |  |
| PATCH | `/resources/{resource_id}` | admin | Naam badalna, ya maintenance par rakhna / wapas available karna. |
| POST | `/resources/{resource_id}/assign` | admin, reception, doctor | Khali bed kisi aaj ke patient (token) ko dena. |
| POST | `/resources/{resource_id}/release` | admin, reception, doctor | Bed khali karna. |

## Triage

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/triage` | reception, doctor, admin | Vitals aur alamaat se AI + safety rules priority nikalte hain aur queue me patient ki jagah badal jati hai. |
| GET | `/triage/symptoms` | public (bina login) | Alamaat ki list (key aur naam). Frontend ka form isi se banta hai. |
| GET | `/triage/{appointment_id}` | reception, doctor, admin | Patient ki triage ki tafseel aur poori history. |
| POST | `/triage/{appointment_id}/override` | reception, doctor, admin | Staff/doctor AI ka faisla badal sakte hain (wajah likhna zaroori). Ye audit log me save hota hai. |
