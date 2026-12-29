const timer = document.querySelector('[data-otp-expires]');
if (timer) {
  const resend = document.querySelector('[data-resend]');
  const expires = Number(timer.dataset.otpExpires) * 1000;
  const tick = () => {
    const seconds = Math.max(0, Math.ceil((expires - Date.now()) / 1000));
    timer.textContent = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
    resend.disabled = seconds > 0;
    return seconds;
  };
  if (tick() > 0) {
    const interval = setInterval(() => { if (!tick()) clearInterval(interval); }, 250);
  }
}
