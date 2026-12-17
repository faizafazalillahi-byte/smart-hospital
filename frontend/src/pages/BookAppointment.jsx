import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useLiveEvents } from "../context/LiveContext.jsx";
import Alert from "../components/Alert.jsx";
import Spinner from "../components/Spinner.jsx";
import { btnPrimary, btnSecondary, cardCls, inputCls, labelCls } from "../components/ui.js";
import { addDaysStr, formatDate, formatTime, groupSchedules, relativeDay, todayStr } from "../utils/format.js";

const MAX_DAYS_AHEAD = 14; // backend rule

export default function BookAppointment() {
  const { doctorId } = useParams();
  const [doctor, setDoctor] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [date, setDate] = useState(todayStr());
  const [slots, setSlots] = useState(null);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [slotsError, setSlotsError] = useState("");
  const [booking, setBooking] = useState(false);
  const [bookError, setBookError] = useState("");
  const [booked, setBooked] = useState(null);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    api.doctor(doctorId).then(setDoctor).catch((e) => setLoadError(e.message));
  }, [doctorId]);

  // If someone else takes a token or the doctor's hours change, the slots reload by themselves
  useLiveEvents((ev) => {
    if (ev.doctor_id === Number(doctorId)) setRefresh((n) => n + 1);
  });

  // Reload the slots when the date changes (or after a booking)
  useEffect(() => {
    if (!date) return;
    let cancelled = false;
    setSlotsLoading(true);
    setSlotsError("");
    api
      .slots(doctorId, date)
      .then((data) => !cancelled && setSlots(data))
      .catch((e) => !cancelled && setSlotsError(e.message))
      .finally(() => !cancelled && setSlotsLoading(false));
    return () => {
      cancelled = true;
    };
  }, [doctorId, date, refresh]);

  async function handleBook() {
    setBookError("");
    setBooking(true);
    try {
      const appt = await api.bookAppointment(Number(doctorId), date);
      setBooked(appt);
      setRefresh((n) => n + 1);
    } catch (err) {
      setBookError(err.message);
      setRefresh((n) => n + 1);
    } finally {
      setBooking(false);
    }
  }

  if (loadError) {
    return (
      <div className="space-y-4">
        <Alert type="error">{loadError}</Alert>
        <Link to="/doctors" className={btnSecondary}>Back to doctors</Link>
      </div>
    );
  }
  if (!doctor) return <Spinner />;

  // Token ban gaya: kamyabi screen
  if (booked) {
    return (
      <div className="mx-auto max-w-md">
        <div className={`${cardCls} text-center`}>
          <div className="text-sm font-medium text-green-700">Token booked</div>
          <div className="my-3 text-6xl font-extrabold text-teal-700" data-testid="token-number">
            #{booked.token_no}
          </div>
          <p className="font-semibold">{booked.doctor_name}</p>
          <p className="text-sm text-slate-500">
            {formatDate(booked.appointment_date)}
            {relativeDay(booked.appointment_date) && ` (${relativeDay(booked.appointment_date)})`}
          </p>
          <p className="mt-3 text-sm text-slate-600">
            Remember this token number.
            {booked.appointment_date === todayStr() && " Use the button below to follow your queue position live."}
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            {booked.appointment_date === todayStr() && (
              <Link to="/live" className={btnPrimary}>View live queue</Link>
            )}
            <Link to="/my-appointments" className={booked.appointment_date === todayStr() ? btnSecondary : btnPrimary}>My tokens</Link>
            <button type="button" className={btnSecondary} onClick={() => setBooked(null)}>
              Book another
            </button>
          </div>
        </div>
      </div>
    );
  }

  const timings = groupSchedules(doctor.schedules);
  const rel = relativeDay(date);
  const percent = slots && slots.total_capacity > 0 ? Math.round((slots.booked / slots.total_capacity) * 100) : 0;

  return (
    <div className="mx-auto max-w-xl space-y-5">
      <Link to="/doctors" className="text-sm font-medium text-teal-700 hover:underline">← Doctors</Link>

      <div className={cardCls}>
        <h1 className="text-xl font-bold">{doctor.name}</h1>
        <p className="text-sm text-slate-500">{doctor.department_name}</p>
        {doctor.hospital_name && <p className="text-sm font-medium text-teal-700">{doctor.hospital_name}</p>}
        <ul className="mt-3 space-y-0.5 text-sm text-slate-600">
          {timings.map((t) => (
            <li key={t.time}>{t.days}: {t.time}</li>
          ))}
        </ul>
      </div>

      <div className={cardCls}>
        <label htmlFor="date" className={labelCls}>Choose a date</label>
        <input id="date" type="date" className={inputCls} value={date}
          min={todayStr()} max={addDaysStr(MAX_DAYS_AHEAD)}
          onChange={(e) => {
            setDate(e.target.value);
            setBookError("");
          }} />
        {rel && <p className="mt-1 text-xs text-slate-500">{rel}</p>}

        <div className="mt-5">
          {slotsLoading && !slots ? (
            <Spinner text="Checking availability..." />
          ) : slotsError ? (
            <Alert type="error">{slotsError}</Alert>
          ) : slots ? (
            <div className="space-y-4">
              {slots.schedules.length > 0 && (
                <div className="text-sm">
                  <span className="font-medium text-slate-700">Hours that day: </span>
                  {slots.schedules.map((s) => `${formatTime(s.start_time)} – ${formatTime(s.end_time)}`).join(", ")}
                </div>
              )}

              {slots.total_capacity > 0 && (
                <div>
                  <div className="mb-1 flex justify-between text-sm">
                    <span className="text-slate-600">Booked: {slots.booked} / {slots.total_capacity}</span>
                    <span className="font-semibold text-teal-700" data-testid="remaining">
                      {slots.remaining} tokens left
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-200">
                    <div className="h-full rounded-full bg-teal-600" style={{ width: `${percent}%` }} />
                  </div>
                </div>
              )}

              <Alert type={slots.can_book ? "success" : "warning"}>{slots.message}</Alert>
            </div>
          ) : null}
        </div>

        <div className="mt-4 space-y-3">
          <Alert type="error">{bookError}</Alert>
          <button type="button" onClick={handleBook}
            disabled={booking || !slots || !slots.can_book || slotsLoading}
            className={`${btnPrimary} w-full`}>
            {booking ? "Booking..." : "Confirm token"}
          </button>
        </div>
      </div>
    </div>
  );
}
