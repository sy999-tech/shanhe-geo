let recoveryPending = null;
function showRecoveryLink() {}
async function recoveryOpen(mode) {
  if (mode === 'bind') return dialog('生成恢复码', `<p class="hint">请先确认当前密码。新的一组恢复码会立即使旧码失效。恢复码只显示一次，请妥善保管，不要分享给他人。</p><form data-recovery-form="recovery-codes"><label>当前密码<input type="password" name="password" required autocomplete="current-password"></label><button class="primary" type="submit">生成新恢复码</button></form>`);
  if (mode === 'request') return dialog('找回密码', `<p class="hint">填写学号、申请理由和新密码，开发者会核验身份后审核。请保存申请编号并通过可信渠道联系开发者核验。申请七天内有效；批准前原密码不变。</p><form data-recovery-form="manual-recovery-request"><label>学号<input name="student" maxlength="32" required autocomplete="username"></label><label>申请理由<textarea name="reason" maxlength="500" required></textarea></label><label>新密码<input type="password" name="password" minlength="8" maxlength="128" required autocomplete="new-password"></label><label>确认新密码<input type="password" name="confirmation" minlength="8" maxlength="128" required autocomplete="new-password"></label><button class="primary" type="submit">提交申请</button></form><button type="button" class="link" data-recovery="code">使用已保存的恢复码</button>`);
  if (mode === 'code') return dialog('使用恢复码', `<p class="hint">输入此前保存的恢复码。重置成功后所有恢复码及登录会话都失效，请重新登录并生成新码。</p><form data-recovery-form="recovery-reset"><label>学号<input name="student" maxlength="32" required autocomplete="username"></label><label>恢复码<input name="code" required autocomplete="off" spellcheck="false"></label><label>新密码<input type="password" name="password" minlength="8" maxlength="128" required autocomplete="new-password"></label><label>确认新密码<input type="password" name="confirmation" minlength="8" maxlength="128" required autocomplete="new-password"></label><button class="primary" type="submit">重置密码</button></form>`);
  if (mode === 'review') {
    try {
      const result = await api('manual-recovery-requests');
      const cards = result.requests.map(r => `<article class="entry"><strong>学号：${esc(r.student)}</strong><p>编号：${esc(r.id)} · ${esc(new Date(r.created * 1000).toLocaleString('zh-CN'))}</p><p>理由：${esc(r.reason)}</p><form data-recovery-form="manual-recovery-review"><input type="hidden" name="id" value="${esc(r.id)}"><label>处理<select name="decision"><option value="reject">拒绝</option><option value="approve">同意并重置密码</option></select></label><label class="check"><input type="checkbox" name="verified" value="yes">我已通过可信渠道核验申请人身份与申请编号</label><label>开发者当前密码<input type="password" name="password" required autocomplete="current-password"></label><button type="submit" class="primary">提交审核</button></form></article>`).join('');
      dialog('密码找回申请', `<p class="hint">不得仅凭学号或理由批准。请通过独立可信渠道核验申请人身份、申请编号；批准会立即更改密码并使其会话和恢复码失效。申请七天后过期。</p>${cards || '<p>暂无待审核申请</p>'}`);
    } catch (err) { toast(err.message); }
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-recovery]');
  if (b) { e.preventDefault(); recoveryOpen(b.dataset.recovery); }
});
document.addEventListener('submit', async e => {
  const form = e.target;
  if (!form.dataset.recoveryForm) return;
  e.preventDefault(); e.stopImmediatePropagation();
  const action = form.dataset.recoveryForm, data = new FormData(form);
  if ((action === 'recovery-reset' || action === 'manual-recovery-request') && data.get('password') !== data.get('confirmation')) { toast('两次密码不一致'); return; }
  data.delete('confirmation');
  if (action === 'manual-recovery-review' && data.get('decision') === 'approve') {
    if (data.get('verified') !== 'yes') { toast('请先通过可信渠道核验身份与编号'); return; }
    if (!confirm('确认已独立核验身份并批准该申请？批准将立即重置密码。')) return;
  }
  const button = form.querySelector('[type=submit]'); button.disabled = true;
  try {
    const result = await api(action, data);
    if (action === 'recovery-codes') {
      dialog('请保存恢复码', '<p class="hint">这些码只显示一次，请保存在安全的地方。每个码只能使用一次；任一码重置成功后其余码也会失效。请勿分享或截图公开。</p><textarea id="recovery-code-list" rows="8" readonly aria-label="恢复码"></textarea>');
      document.getElementById('recovery-code-list').value = result.codes.join('\n');
    } else if (action === 'manual-recovery-request') {
      dialog('申请已提交', `<p>申请编号：<strong>${esc(result.reference)}</strong></p><p class="hint">请保存编号并通过可信渠道联系开发者核验身份。若资料对应账号，开发者会审核；批准后可用提交的新密码登录。申请七天后过期。</p>`);
    } else if (action === 'manual-recovery-review') {
      toast('审核已处理'); await recoveryOpen('review');
    } else {
      modal.close(); await load(); toast('密码已重置，请重新登录并生成新恢复码');
    }
  } catch (err) { toast(err.message); } finally { button.disabled = false; }
}, true);
