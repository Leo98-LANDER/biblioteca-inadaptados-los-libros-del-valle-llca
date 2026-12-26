// Rivendell: la portada del valle, el modo día y noche, y los secretos de la biblioteca.
// Se carga antes que app.js, que le presta sus funciones con Rivendell.conectar(...).
// Para agregar un secreto: súmalo a SECRETOS y llama a encontrar("su-clave") cuando ocurra.
"use strict";
const Rivendell = (() => {
const SECRETOS = {
  mellon: "La palabra que abre las puertas",
  paso: "El puente que nadie cruza",
  anillo: "El anillo que esconde",
  desayuno: "El segundo desayuno",
  luna: "Las letras de luna",
  banquito: "El banquito del estante alto",
};
const TOTAL = Object.keys(SECRETOS).length;
const CLAVE_SECRETOS = "biblioteca_secretos";
const CLAVE_TITULO = "biblioteca_titulo";
const CLAVE_TEMA = "biblioteca_tema";
const LIBRO_DESTACADO = "La Comunidad del Anillo";

const leer = clave => { try { return localStorage.getItem(clave); } catch { return null; } };
const escribir = (clave, valor) => {
  try { valor === null ? localStorage.removeItem(clave) : localStorage.setItem(clave, valor); } catch { /* sin almacenamiento: dura lo que la página */ }
};
const por_id = id => document.getElementById(id);
// Sin mayúsculas, acentos ni signos: así da igual cómo se escriba un secreto.
const simplificar = texto => texto.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();

let app = null;  // las funciones de app.js

// ---------- dibujos ----------

// «mellon» en tengwar, modo de Beleriand. Contornos de Tengwar Annatar, de Johan Winge (uso no comercial).
const html_mellon = clase => `<svg class="${clase}" viewBox="7 -190 1808 349" role="img" aria-label="La palabra «mellon» en letras élficas"><path fill="currentColor" d="M201 0 121 -2Q78 -2 52 2Q46 3 42 3Q39 3 39 0Q39 -5 43 -9Q49 -16 51 -26Q52 -30 53 -35Q54 -49 54 -108Q54 -141 40 -141Q31 -141 24 -135Q19 -131 14 -131Q11 -131 11 -134Q11 -142 26 -155Q43 -170 60 -174Q64 -174 67 -174Q82 -174 86 -153Q87 -144 87 -131Q87 -115 87 -115Q88 -115 92 -120Q106 -137 133 -155Q164 -175 191 -178L196 -178Q224 -178 241 -154Q253 -138 255 -119Q255 -117 255 -111Q255 -70 216 -30L226 -30Q258 -30 272 -40Q278 -45 279 -46Q281 -47 283 -47Q287 -47 287 -44Q287 -37 276 -26Q257 -7 229 -2Q227 -2 224 -1Q215 0 201 0ZM145 -32 178 -31Q194 -31 203 -38Q206 -39 208 -41Q220 -55 221 -79Q222 -81 222 -83Q222 -120 193 -136Q180 -144 168 -144Q152 -144 133 -135Q99 -119 89 -84Q88 -81 88 -78Q87 -75 85 -56Q83 -40 76 -28H77Q109 -32 145 -32ZM330 -135Q330 -142 343 -155Q361 -173 377 -177Q381 -178 384 -178Q400 -178 411 -165Q419 -156 435 -125L448 -101Q474 -51 477 -46Q486 -32 493 -28Q495 -28 496 -27Q498 -27 501 -27Q504 -27 511 -33Q520 -42 526 -42Q529 -42 529 -39Q529 -33 516 -19Q499 -2 484 2Q480 3 477 3Q463 3 452 -13Q447 -20 432 -49L408 -93L407 -91Q385 -59 383 -58Q339 3 311 3Q304 3 298 -3Q290 -9 289 -14Q289 -22 303 -34Q314 -44 319 -44Q321 -44 326 -38Q333 -30 339 -30Q342 -30 344 -32Q344 -32 346 -35Q360 -52 385 -88L400 -109L395 -118Q388 -132 382 -139Q372 -148 361 -148Q356 -148 348 -141Q341 -134 336 -133Q335 -132 334 -132Q330 -132 330 -135ZM824 -165Q868 -165 885 -178L893 -184Q896 -186 899 -186Q902 -186 902 -183Q902 -175 888 -162Q882 -156 875 -152Q852 -135 819 -132Q808 -132 794 -132Q766 -132 711 -139Q686 -142 679 -142Q678 -142 678 -142L662 -129Q621 -92 604 -63Q587 -33 587 -1Q587 45 618 78Q647 110 693 119Q708 122 724 122Q765 122 797 105Q831 87 848 53Q855 39 856 30Q856 28 856 26Q856 19 849 11Q842 2 841 -3Q840 -5 840 -8Q840 -21 852 -30Q859 -35 867 -35Q880 -35 886 -20Q890 -13 890 -3Q890 32 850 78Q834 97 819 109Q763 156 696 156Q645 156 606 128Q570 102 558 61Q554 45 554 28Q554 -21 592 -73Q616 -106 656 -142Q658 -144 658 -144Q658 -145 630 -147Q622 -147 615 -147Q571 -147 554 -134L547 -128Q544 -126 540 -126Q538 -126 538 -129Q538 -136 551 -150Q567 -164 584 -172Q607 -181 643 -181Q673 -181 734 -173Q795 -165 824 -165ZM1211 -165Q1255 -165 1272 -178L1279 -184Q1282 -186 1285 -186Q1288 -186 1288 -183Q1288 -175 1274 -162Q1268 -156 1262 -152Q1239 -135 1205 -132Q1195 -132 1180 -132Q1153 -132 1098 -139Q1073 -142 1065 -142Q1065 -142 1064 -142L1049 -129Q1008 -92 991 -63Q974 -33 974 -1Q974 45 1005 78Q1034 110 1079 119Q1095 122 1111 122Q1151 122 1184 105Q1218 87 1235 53Q1242 39 1243 30Q1243 28 1243 26Q1243 19 1236 11Q1229 2 1227 -3Q1227 -5 1227 -8Q1227 -21 1239 -30Q1246 -35 1254 -35Q1267 -35 1273 -20Q1276 -13 1276 -3Q1276 32 1237 78Q1221 97 1206 109Q1149 156 1083 156Q1031 156 992 128Q956 102 945 61Q940 45 940 28Q940 -21 979 -73Q1003 -106 1043 -142Q1045 -144 1045 -144Q1045 -145 1016 -147Q1008 -147 1002 -147Q958 -147 941 -134L933 -128Q930 -126 927 -126Q924 -126 924 -129Q924 -136 938 -150Q953 -164 971 -172Q994 -181 1030 -181Q1059 -181 1121 -173Q1181 -165 1211 -165ZM1317 -68Q1317 -103 1342 -135Q1363 -161 1388 -172Q1401 -178 1412 -178Q1446 -178 1446 -155Q1446 -146 1440 -138Q1432 -128 1419 -128Q1411 -128 1403 -135Q1395 -142 1391 -143Q1388 -144 1386 -144Q1372 -144 1364 -138Q1358 -134 1354 -118Q1351 -107 1351 -97Q1351 -59 1378 -40Q1392 -31 1405 -30Q1425 -30 1447 -39Q1466 -46 1476 -58Q1485 -68 1487 -90L1490 -116Q1494 -146 1513 -165Q1517 -168 1520 -170Q1529 -178 1534 -178Q1537 -178 1537 -175Q1537 -171 1533 -166Q1526 -158 1523 -144Q1521 -131 1521 -112Q1521 -82 1527 -44Q1528 -32 1528 -27Q1528 -22 1518 -10Q1506 3 1498 3Q1495 3 1494 -1L1489 -51Q1489 -51 1480 -42Q1432 3 1379 3Q1355 3 1337 -15Q1325 -29 1319 -50Q1317 -59 1317 -68ZM1621 -174Q1637 -174 1640 -153Q1642 -144 1642 -131Q1642 -115 1642 -115Q1642 -115 1646 -120Q1652 -127 1661 -135Q1697 -167 1730 -175Q1740 -178 1749 -178Q1773 -178 1790 -160Q1804 -146 1809 -125Q1811 -116 1811 -106Q1811 -77 1791 -47Q1772 -18 1745 -5Q1730 3 1714 3Q1689 3 1684 -13Q1683 -15 1683 -18Q1683 -28 1692 -37Q1700 -45 1710 -45Q1718 -45 1727 -38Q1734 -32 1739 -31Q1741 -30 1743 -30Q1755 -30 1764 -36Q1764 -36 1765 -37Q1770 -41 1775 -57Q1778 -67 1778 -77Q1778 -112 1753 -133Q1739 -144 1722 -144Q1698 -144 1673 -125Q1665 -120 1660 -115Q1648 -101 1643 -76L1637 -48Q1631 -21 1612 -6L1610 -4Q1601 3 1597 3Q1594 3 1594 1Q1594 0 1594 0Q1594 -3 1598 -9Q1606 -20 1607 -35Q1608 -49 1608 -108Q1608 -141 1594 -141Q1585 -141 1578 -135Q1573 -131 1569 -131Q1566 -131 1566 -134Q1566 -142 1580 -155Q1597 -170 1615 -174Q1618 -174 1621 -174Z"/></svg>`;
const ESCENA = `<svg class="valle-escena" viewBox="0 60 1440 540" preserveAspectRatio="xMinYMax slice" role="img" aria-label="Valle al atardecer con cascadas, un puente y una biblioteca de arcos iluminados"><defs><linearGradient id="cielo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--c1)"/><stop offset=".62" style="stop-color:var(--c2)"/></linearGradient></defs><rect width="1440" height="600" fill="url(#cielo)"/><g class="sol"><circle cx="800" cy="236" r="120" fill="#fff0c4" opacity=".45"/><circle cx="800" cy="236" r="58" fill="#fff6dc"/></g><path d="M420 330 L560 170 L640 250 L760 90 L860 230 L960 130 L1090 260 L1230 80 L1440 270 L1440 600 L420 600 Z" fill="var(--m1)"/><path d="M760 90 L860 230 L800 300 L770 200 Z M1230 80 L1440 270 L1330 330 L1250 200 Z M560 170 L640 250 L600 300 Z" fill="var(--m2)"/><path d="M500 420 Q620 330 720 360 Q800 380 860 340 Q980 290 1080 330 Q1220 250 1440 230 L1440 600 L500 600 Z" fill="var(--v1)"/><path d="M735 362 Q739 447 729 532 L763 532 Q755 447 755 362 Z" fill="#dcefe8"/><path d="M747 362 Q749 447 751 532 L763 532 Q755 447 755 362 Z" fill="#a9cfc6"/><ellipse cx="746" cy="532" rx="34" ry="7" fill="#eef8f3" opacity=".7"/><path d="M1330 262 Q1336 397 1321 532 L1372 532 Q1360 397 1360 262 Z" fill="#dcefe8"/><path d="M1348 262 Q1351 397 1354 532 L1372 532 Q1360 397 1360 262 Z" fill="#a9cfc6"/><ellipse cx="1346" cy="532" rx="51" ry="10" fill="#eef8f3" opacity=".7"/><path d="M1388 300 Q1391 416 1383 532 L1410 532 Q1404 416 1404 300 Z" fill="#dcefe8"/><path d="M1398 300 Q1399 416 1401 532 L1410 532 Q1404 416 1404 300 Z" fill="#a9cfc6"/><ellipse cx="1397" cy="532" rx="27" ry="6" fill="#eef8f3" opacity=".7"/><path d="M780 470 Q900 400 1040 420 Q1180 400 1310 470 L1330 600 L760 600 Z" fill="var(--v2)"/><path d="M1042 268 C1046 218 1107 194 1125 148 C1143 194 1204 218 1208 268 Z" fill="#3c7568"/><path d="M1125 148 C1143 194 1204 218 1208 268 L1125 268 Z" fill="#2a584e"/><path d="M1125 148 V268 M1125 148 Q1086 208 1086 268 M1125 148 Q1164 208 1164 268" fill="none" stroke="#e9c46a" stroke-width="2"/><path d="M1125 118 L1128 152 L1122 152 Z" fill="#e9c46a"/><rect x="1050" y="268" width="150" height="96" fill="#f0e2bf"/><rect x="1158" y="268" width="42" height="96" fill="#b99b6b" opacity=".45"/><path d="M1059 364 L1059 316 Q1059 299 1075 285 Q1091 299 1091 316 L1091 364 Z" fill="var(--l1)"/><path d="M1075 364 L1075 285 Q1091 299 1091 316 L1091 364 Z" fill="var(--l2)"/><path d="M1109 364 L1109 316 Q1109 299 1125 285 Q1141 299 1141 316 L1141 364 Z" fill="var(--l1)"/><path d="M1125 364 L1125 285 Q1141 299 1141 316 L1141 364 Z" fill="var(--l2)"/><path d="M1159 364 L1159 316 Q1159 299 1175 285 Q1191 299 1191 316 L1191 364 Z" fill="var(--l1)"/><path d="M1175 364 L1175 285 Q1191 299 1191 316 L1191 364 Z" fill="var(--l2)"/><rect x="1040" y="364" width="170" height="8" fill="#d8c296"/><path d="M872 322 C876 270 937 244 955 197 C973 244 1034 270 1038 322 Z" fill="#3c7568"/><path d="M955 197 C973 244 1034 270 1038 322 L955 322 Z" fill="#2a584e"/><path d="M955 197 V322 M955 197 Q916 260 916 322 M955 197 Q994 260 994 322" fill="none" stroke="#e9c46a" stroke-width="2"/><path d="M955 167 L958 201 L952 201 Z" fill="#e9c46a"/><rect x="880" y="322" width="150" height="100" fill="#f0e2bf"/><rect x="988" y="322" width="42" height="100" fill="#b99b6b" opacity=".45"/><path d="M889 422 L889 372 Q889 354 905 340 Q921 354 921 372 L921 422 Z" fill="var(--l1)"/><path d="M905 422 L905 340 Q921 354 921 372 L921 422 Z" fill="var(--l2)"/><path d="M939 422 L939 372 Q939 354 955 340 Q971 354 971 372 L971 422 Z" fill="var(--l1)"/><path d="M955 422 L955 340 Q971 354 971 372 L971 422 Z" fill="var(--l2)"/><path d="M989 422 L989 372 Q989 354 1005 340 Q1021 354 1021 372 L1021 422 Z" fill="var(--l1)"/><path d="M1005 422 L1005 340 Q1021 354 1021 372 L1021 422 Z" fill="var(--l2)"/><rect x="870" y="422" width="170" height="8" fill="#d8c296"/><path d="M1177 330 C1181 282 1231 259 1245 215 C1259 259 1309 282 1313 330 Z" fill="#3c7568"/><path d="M1245 215 C1259 259 1309 282 1313 330 L1245 330 Z" fill="#2a584e"/><path d="M1245 215 V330 M1245 215 Q1214 272 1214 330 M1245 215 Q1276 272 1276 330" fill="none" stroke="#e9c46a" stroke-width="2"/><path d="M1245 185 L1248 219 L1242 219 Z" fill="#e9c46a"/><rect x="1185" y="330" width="120" height="92" fill="#f0e2bf"/><rect x="1271" y="330" width="34" height="92" fill="#b99b6b" opacity=".45"/><path d="M1196 422 L1196 376 Q1196 361 1215 347 Q1234 361 1233 376 L1234 422 Z" fill="var(--l1)"/><path d="M1215 422 L1215 347 Q1234 361 1233 376 L1234 422 Z" fill="var(--l2)"/><path d="M1256 422 L1256 376 Q1256 361 1275 347 Q1294 361 1294 376 L1294 422 Z" fill="var(--l1)"/><path d="M1275 422 L1275 347 Q1294 361 1294 376 L1294 422 Z" fill="var(--l2)"/><rect x="1175" y="422" width="140" height="8" fill="#d8c296"/><path d="M977 372 C981 328 1057 307 1080 267 C1103 307 1179 328 1183 372 Z" fill="#3c7568"/><path d="M1080 267 C1103 307 1179 328 1183 372 L1080 372 Z" fill="#2a584e"/><path d="M1080 267 V372 M1080 267 Q1031 320 1031 372 M1080 267 Q1129 320 1129 372" fill="none" stroke="#e9c46a" stroke-width="2"/><path d="M1080 237 L1083 271 L1077 271 Z" fill="#e9c46a"/><rect x="985" y="372" width="190" height="84" fill="#f0e2bf"/><rect x="1122" y="372" width="53" height="84" fill="#b99b6b" opacity=".45"/><path d="M994 456 L994 414 Q994 401 1009 387 Q1024 401 1024 414 L1024 456 Z" fill="var(--l1)"/><path d="M1009 456 L1009 387 Q1024 401 1024 414 L1024 456 Z" fill="var(--l2)"/><path d="M1041 456 L1041 414 Q1041 401 1056 387 Q1071 401 1071 414 L1071 456 Z" fill="var(--l1)"/><path d="M1056 456 L1056 387 Q1071 401 1071 414 L1071 456 Z" fill="var(--l2)"/><path d="M1089 456 L1089 414 Q1089 401 1104 387 Q1119 401 1119 414 L1119 456 Z" fill="var(--l1)"/><path d="M1104 456 L1104 387 Q1119 401 1119 414 L1119 456 Z" fill="var(--l2)"/><path d="M1136 456 L1136 414 Q1136 401 1151 387 Q1166 401 1166 414 L1166 456 Z" fill="var(--l1)"/><path d="M1151 456 L1151 387 Q1166 401 1166 414 L1166 456 Z" fill="var(--l2)"/><rect x="975" y="456" width="210" height="8" fill="#d8c296"/><path d="M560 474 Q690 420 880 440 L880 456 Q690 438 560 492 Z" fill="#e8d6a8"/><path d="M590 484 Q640 452 690 470 Q700 520 690 560 L678 560 Q684 500 640 486 Q604 500 602 560 L590 560 Z M700 462 Q760 440 820 456 Q832 510 826 560 L814 560 Q818 490 764 474 Q716 490 712 560 L700 560 Z" fill="#c7b182"/><g transform="scale(1.18 1)"><path d="M0 90 Q120 60 230 96 Q360 110 440 190 Q520 260 540 380 Q560 480 640 540 L700 600 L0 600 Z" fill="var(--p1)"/><path d="M440 190 Q520 260 540 380 Q560 480 640 540 L700 600 L600 600 Q500 520 480 400 Q470 280 400 164 Z" fill="var(--p2)"/><path d="M520 330 Q525 448 513 566 L554 566 Q544 448 544 330 Z" fill="#dcefe8"/><path d="M534 330 Q537 448 539 566 L554 566 Q544 448 544 330 Z" fill="#a9cfc6"/><ellipse cx="533" cy="566" rx="41" ry="8" fill="#eef8f3" opacity=".7"/></g><path d="M0 560 Q300 520 620 556 Q900 590 1160 548 Q1320 530 1440 552 L1440 601 L0 601 Z" fill="var(--suelo)"/><path d="M1384 575 Q1400 462 1390 338 L1401 338 Q1412 462 1411 575 Z" fill="#d9d2bd"/><path d="M1400 575 Q1410 462 1398 338 L1401 338 Q1412 462 1411 575 Z" fill="#8f8a76"/><ellipse cx="1457" cy="364" rx="37" ry="23" fill="#a8651f"/><ellipse cx="1412" cy="362" rx="31" ry="20" fill="#a8651f"/><ellipse cx="1377" cy="350" rx="31" ry="27" fill="#a8651f"/><ellipse cx="1383" cy="336" rx="44" ry="24" fill="#a8651f"/><ellipse cx="1446" cy="373" rx="37" ry="29" fill="#a8651f"/><ellipse cx="1390" cy="340" rx="40" ry="21" fill="#a8651f"/><ellipse cx="1380" cy="355" rx="38" ry="29" fill="#a8651f"/><ellipse cx="1394" cy="274" rx="38" ry="22" fill="#d99a2b"/><ellipse cx="1339" cy="305" rx="41" ry="27" fill="#d99a2b"/><ellipse cx="1470" cy="336" rx="38" ry="21" fill="#d99a2b"/><ellipse cx="1330" cy="272" rx="43" ry="19" fill="#d99a2b"/><ellipse cx="1446" cy="276" rx="36" ry="20" fill="#d99a2b"/><ellipse cx="1400" cy="327" rx="36" ry="20" fill="#d99a2b"/><ellipse cx="1451" cy="368" rx="43" ry="27" fill="#d99a2b"/><ellipse cx="1388" cy="358" rx="49" ry="26" fill="#d99a2b"/><ellipse cx="1384" cy="282" rx="38" ry="24" fill="#f4c95d"/><ellipse cx="1360" cy="257" rx="50" ry="24" fill="#f4c95d"/><ellipse cx="1315" cy="306" rx="32" ry="25" fill="#f4c95d"/><ellipse cx="1381" cy="348" rx="42" ry="20" fill="#f4c95d"/><ellipse cx="1330" cy="279" rx="43" ry="29" fill="#f4c95d"/><ellipse cx="1391" cy="291" rx="32" ry="24" fill="#f4c95d"/><path d="M684 580 Q692 524 688 462 L693 462 Q699 524 698 580 Z" fill="#d9d2bd"/><path d="M692 580 Q697 524 691 462 L693 462 Q699 524 698 580 Z" fill="#8f8a76"/><ellipse cx="735" cy="455" rx="18" ry="10" fill="#a8651f"/><ellipse cx="718" cy="471" rx="20" ry="13" fill="#a8651f"/><ellipse cx="700" cy="439" rx="24" ry="11" fill="#a8651f"/><ellipse cx="713" cy="481" rx="22" ry="11" fill="#a8651f"/><ellipse cx="710" cy="432" rx="23" ry="12" fill="#a8651f"/><ellipse cx="730" cy="448" rx="17" ry="12" fill="#a8651f"/><ellipse cx="699" cy="465" rx="21" ry="14" fill="#a8651f"/><ellipse cx="710" cy="432" rx="17" ry="12" fill="#d99a2b"/><ellipse cx="713" cy="433" rx="20" ry="13" fill="#d99a2b"/><ellipse cx="728" cy="468" rx="20" ry="10" fill="#d99a2b"/><ellipse cx="698" cy="441" rx="23" ry="13" fill="#d99a2b"/><ellipse cx="678" cy="479" rx="16" ry="10" fill="#d99a2b"/><ellipse cx="688" cy="441" rx="20" ry="15" fill="#d99a2b"/><ellipse cx="698" cy="421" rx="24" ry="11" fill="#d99a2b"/><ellipse cx="701" cy="470" rx="16" ry="11" fill="#d99a2b"/><ellipse cx="696" cy="423" rx="24" ry="12" fill="#f4c95d"/><ellipse cx="691" cy="416" rx="24" ry="13" fill="#f4c95d"/><ellipse cx="677" cy="455" rx="16" ry="10" fill="#f4c95d"/><ellipse cx="718" cy="412" rx="21" ry="12" fill="#f4c95d"/><ellipse cx="692" cy="447" rx="21" ry="12" fill="#f4c95d"/><ellipse cx="714" cy="420" rx="20" ry="9" fill="#f4c95d"/><path d="M1294 585 Q1303 522 1297 452 L1304 452 Q1310 522 1309 585 Z" fill="#d9d2bd"/><path d="M1303 585 Q1308 522 1301 452 L1304 452 Q1310 522 1309 585 Z" fill="#8f8a76"/><ellipse cx="1336" cy="461" rx="18" ry="15" fill="#a8651f"/><ellipse cx="1278" cy="478" rx="19" ry="16" fill="#a8651f"/><ellipse cx="1269" cy="426" rx="22" ry="15" fill="#a8651f"/><ellipse cx="1295" cy="449" rx="26" ry="11" fill="#a8651f"/><ellipse cx="1331" cy="472" rx="24" ry="16" fill="#a8651f"/><ellipse cx="1311" cy="468" rx="27" ry="11" fill="#a8651f"/><ellipse cx="1280" cy="446" rx="27" ry="15" fill="#a8651f"/><ellipse cx="1309" cy="457" rx="18" ry="11" fill="#d99a2b"/><ellipse cx="1310" cy="413" rx="17" ry="15" fill="#d99a2b"/><ellipse cx="1303" cy="438" rx="25" ry="16" fill="#d99a2b"/><ellipse cx="1262" cy="418" rx="17" ry="11" fill="#d99a2b"/><ellipse cx="1296" cy="407" rx="27" ry="11" fill="#d99a2b"/><ellipse cx="1285" cy="471" rx="24" ry="12" fill="#d99a2b"/><ellipse cx="1281" cy="439" rx="26" ry="14" fill="#d99a2b"/><ellipse cx="1278" cy="440" rx="27" ry="16" fill="#d99a2b"/><ellipse cx="1325" cy="454" rx="19" ry="13" fill="#f4c95d"/><ellipse cx="1282" cy="420" rx="20" ry="15" fill="#f4c95d"/><ellipse cx="1283" cy="408" rx="20" ry="11" fill="#f4c95d"/><ellipse cx="1313" cy="457" rx="24" ry="13" fill="#f4c95d"/><ellipse cx="1267" cy="403" rx="22" ry="15" fill="#f4c95d"/><ellipse cx="1254" cy="453" rx="19" ry="15" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(891 167) rotate(101)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(609 127) rotate(137)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(934 388) rotate(14)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(779 109) rotate(22)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(988 125) rotate(61)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1124 307) rotate(15)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(686 204) rotate(161)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1156 121) rotate(147)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(966 115) rotate(56)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1130 158) rotate(74)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(707 366) rotate(30)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(875 376) rotate(174)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(665 387) rotate(146)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(752 280) rotate(24)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1289 122) rotate(144)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1193 195) rotate(127)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1104 308) rotate(80)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1159 322) rotate(92)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(814 496) rotate(46)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1358 214) rotate(20)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(867 358) rotate(126)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1306 319) rotate(73)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(634 150) rotate(131)" fill="#e9a23b"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(728 477) rotate(87)" fill="#f4c95d"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(1060 305) rotate(10)" fill="#ffe09a"/><path d="M0 0 Q6 -7 14 0 Q6 7 0 0 Z" transform="translate(639 481) rotate(142)" fill="#ffe09a"/></svg>`;
const SALA = `<svg viewBox="0 0 360 230" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><path d="M0 230 V0 H360 V230 Z" fill="#ffd36e"/><path d="M70 230 V110 Q80 40 180 14 Q280 40 290 110 V230 Z" fill="#fff3cb"/><path d="M96 230 V96 H120 V230 Z M240 230 V96 H264 V230 Z" fill="#a8651f"/><path d="M96 124 H264 M96 156 H264 M96 188 H264" stroke="#a8651f" stroke-width="6"/><path d="M126 121 V102 H134 V121 Z M138 121 V98 H148 V121 Z M190 121 V104 H198 V121 Z M150 153 V132 H160 V153 Z M206 153 V134 H218 V153 Z M128 185 V164 H140 V185 Z M176 185 V166 H186 V185 Z" fill="#2f6b4a"/><path d="M152 121 V106 H160 V121 Z M202 121 V100 H212 V121 Z M130 153 V136 H138 V153 Z M172 153 V130 H180 V153 Z M196 185 V162 H206 V185 Z" fill="#7a2f2a"/></svg>`;
const HOJA_IZQUIERDA = `<svg viewBox="0 0 180 230" preserveAspectRatio="none" aria-hidden="true" fill="none" stroke="#bfeadd" stroke-width="2.5" stroke-linecap="round"><path d="M176 0 V230 M60 230 V120 Q70 50 176 24 M150 230 Q150 170 118 140 Q96 118 104 92 M150 200 Q130 180 96 184 M134 158 Q150 130 142 104"/><path d="M104 92 q-12 -8 -8 -22 q14 6 8 22 M96 184 q-14 4 -22 -8 q14 -8 22 8 M142 104 q-6 -14 6 -22 q8 12 -6 22 M118 140 q-16 2 -22 -10 q14 -6 22 10"/></svg>`;
const HOJA_DERECHA = `<svg viewBox="0 0 180 230" preserveAspectRatio="none" aria-hidden="true" fill="none" stroke="#bfeadd" stroke-width="2.5" stroke-linecap="round"><path d="M4 0 V230 M120 230 V120 Q110 50 4 24 M30 230 Q30 170 62 140 Q84 118 76 92 M30 200 Q50 180 84 184 M46 158 Q30 130 38 104"/><path d="M76 92 q12 -8 8 -22 q-14 6 -8 22 M84 184 q14 4 22 -8 q-14 -8 -22 8 M38 104 q6 -14 -6 -22 q-8 12 6 22 M62 140 q16 2 22 -10 q-14 -6 -22 10"/></svg>`;
const ANILLO = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="52" r="33" fill="none" stroke="#b9791f" stroke-width="13"/><circle cx="50" cy="50" r="33" fill="none" stroke="#f1c660" stroke-width="9"/><path d="M24 36A31 31 0 0 1 50 19" fill="none" stroke="#fff6d8" stroke-width="3" stroke-linecap="round"/></svg>';
const BANQUITO = '<svg class="banquito" viewBox="0 0 80 60" aria-hidden="true"><path d="M18 14 10 58h7l9-44ZM62 14l8 44h-7l-9-44Z" fill="#5e3c1a"/><path d="M17 38h46v6H16Z" fill="#7a5128"/><rect x="6" y="6" width="68" height="10" rx="3" fill="#b98247"/></svg>';

// ---------- modo día y noche ----------

function pintar_tema() {
  const noche = document.documentElement.dataset.tema === "noche";
  const boton = por_id("cambiar-tema");
  boton.innerHTML = noche
    ? '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M1 12h2M21 12h2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>Día'
    : '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M20 14.5A8.5 8.5 0 1 1 9.5 4 7 7 0 0 0 20 14.5Z"/></svg>Noche';
  boton.setAttribute("aria-label", noche ? "Día: cambiar al modo claro" : "Noche: cambiar al modo oscuro");
}
function cambiar_tema() {
  const tema = document.documentElement.dataset.tema === "noche" ? "dia" : "noche";
  document.documentElement.dataset.tema = tema;
  escribir(CLAVE_TEMA, tema);
  pintar_tema();
}

// ---------- la portada del valle ----------

let valle_pintado = false;
function mostrar_valle(visible) {
  const valle = por_id("valle");
  valle.hidden = !visible;
  if (!visible || valle_pintado) return;
  valle_pintado = true;
  const hoy = new Date();
  const es_el_dia = hoy.getMonth() === 11 && hoy.getDate() === 25;
  valle.innerHTML = `<div class="valle-cielo">${ESCENA}
      <button class="luna" id="luna" type="button" aria-label="La luna sobre el valle"></button>
      <div class="letras-de-luna" id="letras-de-luna" hidden>${html_mellon("mellon")}<span>Solo se leen con esta luna: di «amigo» y entra.</span></div>
      <div class="valle-texto"><div>${html_mellon("mellon")}
        <p class="valle-titulo">Los libros del valle</p>
        <p class="valle-bajada">Busca, elige y quédate a leer bajo los arcos.</p></div></div>
    </div>
    <div class="destacado"><div class="destacado-interior">
      <div class="destacado-libro"><button class="anillo" id="anillo" type="button" aria-label="El anillo">${ANILLO}</button><span aria-hidden="true">${LIBRO_DESTACADO}</span></div>
      <div class="destacado-texto"><h2>${LIBRO_DESTACADO}</h2>
        <p>${es_el_dia ? "Un día como hoy, 25 de diciembre," : "Un 25 de diciembre,"} los Nueve partieron de Rivendell. Buen momento para empezar el viaje de J. R. R. Tolkien.</p></div>
      <a class="destacado-enlace" id="destacado-enlace" href="#catalogo" hidden>Ver el libro</a>
    </div></div>`;
  const luna = por_id("luna");
  let espera = null;
  luna.addEventListener("pointerenter", () => { espera = setTimeout(leer_la_luna, 1500); });
  luna.addEventListener("pointerleave", () => clearTimeout(espera));
  luna.addEventListener("click", leer_la_luna);
  por_id("anillo").addEventListener("click", ponerse_el_anillo);
  // El enlace aparece solo si el libro sigue en el catálogo.
  app.pedir("GET", `/libros?${new URLSearchParams({ titulo: LIBRO_DESTACADO, limit: 1 })}`).then(r => {
    if (r.codigo !== 200 || r.datos[0]?.nombre !== LIBRO_DESTACADO) return;
    por_id("destacado-enlace").href = `#libro-${r.datos[0].id}`;
    por_id("destacado-enlace").hidden = false;
  }).catch(() => { /* sin conexión: el catálogo ya avisa */ });
}

// ---------- secretos ----------

const guardados = () => { try { return JSON.parse(leer(CLAVE_SECRETOS)) || []; } catch { return []; } };
const encontrados = new Set(guardados().filter(clave => clave in SECRETOS));

let temporizador_de_aviso = null;
function avisar(texto, detalle = "", grande = false) {
  const aviso = por_id("aviso-secreto");
  aviso.className = `aviso-secreto visible${grande ? " grande" : ""}`;
  aviso.replaceChildren();
  for (const [etiqueta, contenido] of [["strong", texto], ["span", detalle]]) {
    if (!contenido) continue;
    const linea = document.createElement(etiqueta);
    linea.textContent = contenido;
    aviso.append(linea);
  }
  clearTimeout(temporizador_de_aviso);
  temporizador_de_aviso = setTimeout(() => { aviso.className = "aviso-secreto"; aviso.replaceChildren(); }, 5000);
}

// Anota el secreto y devuelve la línea que lo cuenta. Con el último llega el premio.
function encontrar(clave) {
  const nuevo = !encontrados.has(clave);
  encontrados.add(clave);
  if (nuevo) {
    escribir(CLAVE_SECRETOS, JSON.stringify([...encontrados]));
    pintar_pie();
    if (encontrados.size === TOTAL) setTimeout(entregar_premio, 2500);
  }
  return nuevo ? `Secreto ${encontrados.size} de ${TOTAL}: ${SECRETOS[clave]}` : SECRETOS[clave];
}

function secreto_de_busqueda(texto) {
  if (!["you shall not pass", "you cannot pass", "no puedes pasar", "no pasaras"].includes(simplificar(texto))) return false;
  const pagina = document.querySelector(".pagina");
  pagina.classList.add("temblor");
  setTimeout(() => pagina.classList.remove("temblor"), 900);
  avisar("You shall not pass!", `No puedes pasar. ${encontrar("paso")}`, true);
  return true;
}

let puertas_abiertas = false;
const html_puertas = () => `<div class="chat-puertas${puertas_abiertas ? " abiertas" : ""}" id="chat-puertas" aria-hidden="true">${SALA}<div class="hoja izquierda">${HOJA_IZQUIERDA}</div><div class="hoja derecha">${HOJA_DERECHA}</div></div>`;

// Devuelve la respuesta de Elrond si el mensaje es un secreto; si no, null y el mensaje sigue a la API.
function secreto_de_chat(texto) {
  const limpio = simplificar(texto);
  if (/\bmellon\b/.test(limpio)) {
    puertas_abiertas = true;
    por_id("chat-puertas")?.classList.add("abiertas");
    avisar("Las puertas se abren", encontrar("mellon"));
    return "Has dicho «amigo» en élfico, y las puertas se abren. Pasa: los estantes son tuyos.";
  }
  if (/\b(segundo desayuno|second breakfast)\b/.test(limpio)) {
    avisar("Alguien aquí es medio hobbit", encontrar("desayuno"));
    return "En esta casa se sirve un solo desayuno, aunque los medianos siempre preguntan por el segundo. Llévate un libro largo: ayuda a esperar el almuerzo.";
  }
  return null;
}

let temporizador_del_anillo = null;
function ponerse_el_anillo() {
  document.body.classList.add("con-anillo");
  clearTimeout(temporizador_del_anillo);
  temporizador_del_anillo = setTimeout(() => document.body.classList.remove("con-anillo"), 6000);
  avisar("Los libros se han vuelto invisibles", `Quítatelo pronto. ${encontrar("anillo")}`);
}

function leer_la_luna() {
  const letras = por_id("letras-de-luna");
  if (!letras.hidden) return;
  letras.hidden = false;
  setTimeout(() => { letras.hidden = true; }, 7000);
  avisar("Aparecen letras de luna", encontrar("luna"));
}

// ---------- el estante alto ----------

// paso: "lejos" (no se alcanza a ver), "pregunta", "pistas" o "arriba" (ya se ve el libro).
const estante = { paso: "lejos", libro: null, error: false };

async function libro_al_azar() {
  const primero = await app.pedir("GET", "/libros?limit=1");
  const total = Number.parseInt(primero.encabezados.get("X-Total-Libros") ?? "", 10) || 1;
  const r = await app.pedir("GET", `/libros?limit=1&skip=${Math.floor(Math.random() * total)}`);
  if (r.codigo !== 200 || !r.datos.length) throw new Error("sin libro");
  return r.datos[0];
}

function html_estante() {
  const l = estante.libro;
  const e = valor => app.escapar(valor);
  const repisa = '<div class="estante-libros" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>';
  if (estante.error) return `${repisa}<p>El estante no responde. Inténtalo otra vez en un momento.</p><button class="boton boton-secundario" type="button" data-estante="mirar">Volver a mirar</button>`;
  if (estante.paso === "lejos") return `<button class="estante-tocar" type="button" data-estante="mirar" aria-label="Mirar el estante alto">${repisa}${BANQUITO}</button>`;
  if (estante.paso === "arriba") return `<div class="estante-hallazgo"><span class="miniatura" data-categoria="${e(l.categoria || "")}"><span class="miniatura-inicial">${e(l.nombre.charAt(0))}</span>${app.html_portada(l, "miniatura-imagen")}</span>
      <div><p>Desde el banquito sí se alcanza. Aquí estaba:</p><h2>${e(l.nombre)}</h2><p>${e(app.nombre_de_autor(l.autor_id))}</p>
      <div class="acciones"><a class="boton boton-primario" href="#libro-${e(l.id)}">Ver el libro</a><button class="boton boton-secundario" type="button" data-estante="bajar">Bajar del banquito</button></div></div>${BANQUITO}</div>`;
  const pistas = estante.paso === "pistas"
    ? `Te cuento: lo escribió ${e(app.nombre_de_autor(l.autor_id))}${l.categoria ? `, es de ${e(l.categoria.toLowerCase())}` : ""}${l.nivel_lectura ? ` y va bien para ${e(l.nivel_lectura.toLowerCase())}` : ""}. Su título empieza con «${e(l.nombre.charAt(0))}».`
    : "No alcanzas a ver qué hay allá arriba. ¿Te lo describo o te traigo un banquito?";
  return `${repisa}<p>${pistas}</p><div class="acciones">
    ${estante.paso === "pregunta" ? '<button class="boton boton-secundario" type="button" data-estante="describir">Descríbemelo</button>' : ""}
    <button class="boton boton-primario" type="button" data-estante="subir">Un banquito, por favor</button></div>`;
}
function pintar_estante() {
  const caja = por_id("estante-alto");
  if (!caja) return;
  caja.innerHTML = html_estante();
  app.activar_portadas();
}
async function usar_estante(accion) {
  estante.error = false;
  if (accion === "mirar") {
    try { estante.libro = await libro_al_azar(); estante.paso = "pregunta"; }
    catch { estante.error = true; }
  }
  if (accion === "describir") estante.paso = "pistas";
  if (accion === "subir") { estante.paso = "arriba"; avisar("Ahora sí se ve", encontrar("banquito")); }
  if (accion === "bajar") { estante.paso = "lejos"; estante.libro = null; }
  pintar_estante();
  por_id("estante-alto")?.querySelector("button, a")?.focus({ preventScroll: true });
}

// ---------- el premio ----------

function pintar_pie() {
  const titulo = leer(CLAVE_TITULO);
  por_id("pie-elfico").innerHTML = html_mellon("mellon") + (encontrados.size
    ? `<span>${titulo ? `${app.escapar(titulo)} · ` : ""}${encontrados.size} de ${TOTAL} secretos</span><button class="boton-enlace" type="button" id="olvidar-secretos">Esconderlos otra vez</button>` : "");
}
function entregar_premio() {
  const premio = por_id("premio");
  premio.innerHTML = `${html_mellon("mellon")}<h2 id="premio-titulo">Encontraste los ${TOTAL} secretos</h2>
    <p>Pocos miran una biblioteca con tanta atención. Desde hoy, el valle te reconoce. ¿Cómo quieres que te llame?</p>
    <div class="dialogo-botones"><button class="boton boton-primario" type="button" data-titulo="Amiga de los elfos">Amiga de los elfos</button>
    <button class="boton boton-primario" type="button" data-titulo="Amigo de los elfos">Amigo de los elfos</button></div>`;
  if (!premio.open) premio.showModal();
}
function olvidar_secretos() {
  encontrados.clear();
  escribir(CLAVE_SECRETOS, null); escribir(CLAVE_TITULO, null);
  puertas_abiertas = false;
  por_id("chat-puertas")?.classList.remove("abiertas");
  pintar_pie();
}

function conectar(funciones) {
  app = funciones;
  pintar_tema();
  pintar_pie();
  por_id("cambiar-tema").addEventListener("click", cambiar_tema);
  document.addEventListener("click", evento => {
    const boton = evento.target.closest("[data-estante], [data-titulo], #olvidar-secretos");
    if (!boton) return;
    if (boton.dataset.estante) usar_estante(boton.dataset.estante);
    else if (boton.dataset.titulo) { escribir(CLAVE_TITULO, boton.dataset.titulo); por_id("premio").close(); pintar_pie(); }
    else olvidar_secretos();
  });
  // Si se cerró el premio sin elegir un título, se vuelve a ofrecer en la próxima visita.
  if (encontrados.size === TOTAL && !leer(CLAVE_TITULO)) setTimeout(entregar_premio, 1500);
}

return { conectar, avisar, html_mellon, mostrar_valle, pintar_estante, html_puertas, secreto_de_busqueda, secreto_de_chat };
})();
