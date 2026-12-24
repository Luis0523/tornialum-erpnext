/* Redirige la raíz del escritorio a la pantalla simple TorniAlum */
(function () {
  try {
    var p = window.location.pathname || "";
    if (p === "/desk" || p === "/desk/" || p === "/desk/home" || p === "/desk/home/") {
      window.location.replace("/desk/tornialum");
    }
  } catch (e) {}
})();
