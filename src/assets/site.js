// Mobile menu and publication filters. The page works without this script:
// the menu is then always open and every publication is listed.
(function () {
	'use strict';

	// ---------- Mobile menu ----------
	var toggle = document.querySelector('.nav-toggle');
	var links = document.getElementById('nav-links');
	if (toggle && links) {
		toggle.addEventListener('click', function () {
			var open = links.classList.toggle('open');
			toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
			toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
		});
	}

	// ---------- Copy APA citation ----------
	function copyFallback(text) {
		var ta = document.createElement('textarea');
		ta.value = text;
		ta.setAttribute('readonly', '');
		ta.style.position = 'fixed';
		ta.style.opacity = '0';
		document.body.appendChild(ta);
		ta.select();
		var ok = false;
		try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
		document.body.removeChild(ta);
		return ok ? Promise.resolve() : Promise.reject();
	}

	function copyCitation(text, rich) {
		// Rich text keeps the italics when pasting into Word or Google Docs.
		if (navigator.clipboard && window.ClipboardItem && window.isSecureContext) {
			var item = new ClipboardItem({
				'text/html': new Blob([rich], { type: 'text/html' }),
				'text/plain': new Blob([text], { type: 'text/plain' })
			});
			return navigator.clipboard.write([item]).catch(function () {
				return navigator.clipboard.writeText(text);
			}).catch(function () { return copyFallback(text); });
		}
		if (navigator.clipboard && window.isSecureContext) {
			return navigator.clipboard.writeText(text).catch(function () { return copyFallback(text); });
		}
		return copyFallback(text);
	}

	document.addEventListener('click', function (ev) {
		var btn = ev.target.closest ? ev.target.closest('.copy-apa') : null;
		if (!btn) return;
		var label = btn.innerHTML;
		copyCitation(btn.getAttribute('data-apa'), btn.getAttribute('data-apa-html')).then(function () {
			btn.textContent = 'Copied';
			btn.classList.add('copied');
		}, function () {
			btn.textContent = 'Copy failed';
		}).then(function () {
			setTimeout(function () { btn.innerHTML = label; btn.classList.remove('copied'); }, 1600);
		});
	});

	// ---------- Publication filters ----------
	var list = document.getElementById('pub-list');
	if (!list) return;
	var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-filter]'));
	var search = document.getElementById('pub-search');
	var status = document.getElementById('pub-status');
	var pubs = Array.prototype.slice.call(list.querySelectorAll('.pub'));
	var years = Array.prototype.slice.call(list.querySelectorAll('.pub-year'));
	var current = 'all';

	function norm(s) {
		return s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
	}
	pubs.forEach(function (p) { p._text = norm(p.textContent); });

	function apply() {
		var q = norm(search ? search.value.trim() : '');
		var shown = 0;
		pubs.forEach(function (p) {
			var ok = (current === 'all' || p.getAttribute('data-type') === current) &&
				(!q || p._text.indexOf(q) !== -1);
			p.hidden = !ok;
			if (ok) shown++;
		});
		years.forEach(function (y) {
			y.hidden = !y.querySelector('.pub:not([hidden])');
		});
		if (status) {
			status.textContent = (current === 'all' && !q) ? '' :
				(shown === 0 ? 'No publications match.' : shown + (shown === 1 ? ' publication' : ' publications') + ' shown.');
		}
	}

	chips.forEach(function (c) {
		c.addEventListener('click', function () {
			current = c.getAttribute('data-filter');
			chips.forEach(function (o) { o.setAttribute('aria-pressed', o === c ? 'true' : 'false'); });
			apply();
		});
	});
	if (search) search.addEventListener('input', apply);

	// Allow links such as publications.html#journal
	var hash = location.hash.replace('#', '');
	var start = chips.filter(function (c) { return c.getAttribute('data-filter') === hash; })[0];
	if (start) start.click();
})();
