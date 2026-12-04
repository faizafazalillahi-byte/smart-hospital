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
| GET | `/admin/users` | admin | Admin saare users ki list dekhta hai. |
| POST | `/admin/users` | admin | Admin doctor / reception / admin ka account banata hai. |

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
| GET | `/departments` | public (bina login) | Saare departments (public). |
| POST | `/departments` | admin |  |

## Doctors

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| GET | `/doctors` | public (bina login) | Doctors ki list, timing ke saath (public). ?department_id= se filter. |
| POST | `/doctors` | admin | Admin kisi 'doctor' role wale user ka doctor profile banata hai. |
| GET | `/doctors/me/profile` | doctor | Login doctor ka apna profile. |
| DELETE | `/doctors/schedules/{schedule_id}` | admin, doctor |  |
| GET | `/doctors/{doctor_id}` | public (bina login) |  |
| PATCH | `/doctors/{doctor_id}/availability` | admin, doctor | Doctor available / chutti par (on-off). |
| POST | `/doctors/{doctor_id}/schedules` | admin, doctor |  |
| GET | `/doctors/{doctor_id}/slots` | public (bina login) | Kisi date par doctor ki availability: timing, total tokens, booked, remaining. |

## Queue

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/queue/call-next` | doctor | Doctor 'Next patient' dabata hai: agla patient consultation me chala jata hai. |
| GET | `/queue/doctor/{doctor_id}` | public (bina login) | Public: kis ka token chal raha hai, kitne waiting hain, naye patient ko kitna wait (bina patient ke naam). |
| GET | `/queue/doctor/{doctor_id}/entries` | reception, admin | Reception/Admin: kisi bhi doctor ki aaj ki poori queue (naam ke saath). |
| GET | `/queue/my-status` | patient | Patient apne aaj ke token ki position aur estimated wait dekhta hai. |
| GET | `/queue/today` | doctor | Doctor ki aaj ki poori queue (order me). |
| POST | `/queue/{appointment_id}/complete` | doctor | Doctor consultation khatam karta hai. |
| POST | `/queue/{appointment_id}/no-show` | doctor, reception, admin | Patient bulane par nahi aaya: 'no_show' mark karein, queue aage chalti hai. |

## Triage

| Method | Path | Kaun use kar sakta hai | Kaam |
|---|---|---|---|
| POST | `/triage` | reception, doctor, admin | Vitals aur alamaat se AI + safety rules priority nikalte hain aur queue me patient ki jagah badal jati hai. |
| GET | `/triage/symptoms` | public (bina login) | Alamaat ki list (key aur naam). Frontend ka form isi se banta hai. |
| GET | `/triage/{appointment_id}` | reception, doctor, admin | Patient ki triage ki tafseel aur poori history. |
| POST | `/triage/{appointment_id}/override` | reception, doctor, admin | Staff/doctor AI ka faisla badal sakte hain (wajah likhna zaroori). Ye audit log me save hota hai. |
