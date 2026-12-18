/* SweetAlert 相容的簡易版本：swal(訊息) 顯示對話框 */
function swal(message) {
    function show() {
        var mask = document.createElement('div');
        mask.className = 'swal-mask';
        mask.setAttribute('role', 'alertdialog');
        mask.setAttribute('aria-modal', 'true');
        var box = document.createElement('div');
        box.className = 'swal-box';
        var p = document.createElement('p');
        p.textContent = message;
        var ok = document.createElement('button');
        ok.type = 'button';
        ok.textContent = '確定';
        ok.onclick = function () { document.body.removeChild(mask); };
        box.appendChild(p);
        box.appendChild(ok);
        mask.appendChild(box);
        document.body.appendChild(mask);
        ok.focus();
    }
    if (document.body) show();
    else document.addEventListener('DOMContentLoaded', show);
}
