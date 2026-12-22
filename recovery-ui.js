let recoveryPending = null;
function showRecoveryLink() {}
function recoveryOpen(mode) {
  if (mode === 'bind') dialog('生成恢复码', `<p class="hint">请先确认当前密码。新的一组恢复码会立即使旧码失效。恢复码只显示一次，请妥善保管，不要分享给他人。</p><form data-recovery-form="recovery-codes"><label>当前密码<input type="password" name="password" required autocomplete="current-password"></label><button class="primary" type="submit">生成新恢复码</button></form>`);
  if (mode === 'request') dialog('忘记密码', `<p class="hint">请输入学号和事先保存的恢复码。重置成功后所有恢复码和登录会话都会失效，请重新登录并生成新码。没有预存恢复码的账号无法通过此方式找回。</p><form data-recovery-form="recovery-reset"><label>学号<input name="student" maxlength="32" required autocomplete="username"></label><label>恢复码<input name="code" required autocomplete="off" spellcheck="false"></label><label>新密码<input type="password" name="password" minlength="8" maxlength="128" required autocomplete="new-password"></label><label>确认新密码<input type="password" name="confirmation" minlength="8" maxlength="128" required autocomplete="new-password"></label><button class="primary" type="submit">重置密码</button></form>`);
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
  const button = form.querySelector('[type=submit]'); button.disabled = true;
  try {
    const result = await api(action, data);
    if (action === 'recovery-codes') {
      dialog('请保存恢复码', '<p class="hint">这些码只显示一次，请保存在安全的地方。每个码只能使用一次；任一码重置成功后其余码也会失效。请勿分享或截图公开。</p><textarea id="recovery-code-list" rows="8" readonly aria-label="恢复码"></textarea>');
      document.getElementById('recovery-code-list').value = result.codes.join('\n');
    } else {
      modal.close(); await load(); toast('密码已重置，请重新登录并生成新恢复码');
    }
  } catch (err) { toast(err.message); } finally { button.disabled = false; }
}, true);
