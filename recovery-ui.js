let recoveryPending = null, recoveryShown = false;
const recoveryMatch = location.hash.match(/^#(verify-email|reset-password)=([A-Za-z0-9_-]{43})$/);
if (recoveryMatch) {
  recoveryPending = {kind: recoveryMatch[1], token: recoveryMatch[2]};
  history.replaceState(null, '', location.pathname + location.search);
}
function recoveryOpen(mode) {
  if (mode === 'bind') dialog('绑定邮箱', `<p class="hint">请输入当前密码并验证邮箱。只有验证过的邮箱才能用于找回密码。</p><form data-recovery-form="email-bind"><label>邮箱<input type="email" name="email" maxlength="254" required autocomplete="email"></label><label>当前密码<input type="password" name="password" required autocomplete="current-password"></label><button class="primary" type="submit">发送验证邮件</button></form>`);
  if (mode === 'request') dialog('忘记密码', `<p class="hint">请输入已经验证过的邮箱。未绑定邮箱的账号无法使用此方式找回。</p><form data-recovery-form="recovery-request"><label>已绑定邮箱<input type="email" name="email" maxlength="254" required autocomplete="email"></label><button class="primary" type="submit">发送重置邮件</button></form>`);
  if (mode === 'verify') dialog('验证邮箱', `<p>请确认绑定到当前登录的账号。链接只能使用一次，30 分钟内有效。</p><form data-recovery-form="email-verify"><button class="primary" type="submit">确认绑定</button></form>`);
  if (mode === 'reset') dialog('重置密码', `<p class="hint">链接只能使用一次，30 分钟内有效。重置后其他登录会失效。</p><form data-recovery-form="recovery-reset"><label>新密码<input type="password" name="password" minlength="8" maxlength="128" required autocomplete="new-password"></label><label>确认密码<input type="password" name="confirmation" minlength="8" maxlength="128" required autocomplete="new-password"></label><button class="primary" type="submit">重置密码</button></form>`);
}
function showRecoveryLink() {
  if (!recoveryPending || recoveryShown) return;
  if (recoveryPending.kind === 'verify-email' && !S.user) { toast('请先登录申请绑定的账号，再完成邮箱验证'); return; }
  recoveryShown = true;
  setTimeout(() => { if (recoveryPending) recoveryOpen(recoveryPending.kind === 'verify-email' ? 'verify' : 'reset'); }, 0);
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-recovery]');
  if (b) recoveryOpen(b.dataset.recovery);
});
document.addEventListener('submit', async e => {
  const form = e.target;
  if (!form.dataset.recoveryForm) return;
  e.preventDefault(); e.stopImmediatePropagation();
  const action = form.dataset.recoveryForm, data = new FormData(form);
  if (action === 'recovery-reset' && data.get('password') !== data.get('confirmation')) { toast('两次密码不一致'); return; }
  data.delete('confirmation');
  if (action === 'email-verify' || action === 'recovery-reset') {
    if (!recoveryPending) { toast('链接无效或已过期'); return; }
    data.set('token', recoveryPending.token);
  }
  const button = form.querySelector('[type=submit]'); button.disabled = true;
  try {
    await api(action, data);
    if (action === 'email-verify' || action === 'recovery-reset') recoveryPending = null;
    modal.close();
    if (action === 'recovery-reset') await load();
    toast({'email-bind':'验证邮件已发送，请打开链接并登录当前账号确认','recovery-request':'如果邮箱已绑定，重置邮件将发送至该邮箱','email-verify':'邮箱已验证','recovery-reset':'密码已重置，请重新登录'}[action]);
  } catch (err) { toast(err.message); } finally { button.disabled = false; }
}, true);
