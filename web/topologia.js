// Dibujo esquemático de la cuenca. Cada tramo va SIEMPRE de aguas arriba a aguas abajo:
// las flechas y la animación siguen el orden de los puntos, así que no pueden invertirse.
// Para sumar ciudades (por ejemplo Rosario), agregar el tramo y el nodo acá y en scripts/estado.py.
const TRAMOS = [
  // Afluentes de contexto, sin lectura propia
  { d: "M500 0 C510 40 560 60 596 84", w: 11, name: "Paranaíba", tx: 488, ty: 22, a: "end" },
  { d: "M720 0 C700 40 640 60 604 84", w: 11, name: "Grande", tx: 752, ty: 52, a: "end" },
  { d: "M760 96 C710 104 650 128 603 142", w: 9, name: "Tietê", tx: 748, ty: 90, a: "end" },
  { d: "M760 176 C710 180 650 200 598 210", w: 10, name: "Paranapanema", tx: 752, ty: 170, a: "end" },
  { d: "M20 372 C70 366 110 384 150 398", w: 9, name: "Pilcomayo", tx: 14, ty: 356, a: "start" },
  { d: "M20 590 C80 574 140 610 190 640", w: 11, name: "Bermejo", tx: 14, ty: 574, a: "start" },
  // Paraguay
  { d: "M118 0 C104 60 150 110 140 180 C132 240 150 280 146 330", w: 17, node: "asuncion", name: "Río Paraguay", tx: 160, ty: 60, a: "start", main: 1 },
  { d: "M146 330 C144 370 150 400 156 440", w: 19, node: "clorinda" },
  { d: "M156 440 C162 480 170 510 172 550", w: 21, node: "formosa" },
  { d: "M172 550 C176 620 196 690 240 750", w: 23, node: "formosa" },
  // Paraná
  { d: "M600 80 C604 130 604 180 592 240 C588 262 580 280 576 300", w: 22, node: "itaipu", name: "Alto Paraná", tx: 578, ty: 120, a: "end", main: 1 },
  { d: "M760 352 C700 346 640 366 566 392", w: 13, node: "iguazu" },
  { d: "M576 300 C572 330 570 360 566 392", w: 26, node: "itaipu" },
  { d: "M566 392 C560 430 540 460 516 484", w: 29, node: "posadas" },
  { d: "M516 484 C490 512 470 530 444 552", w: 31, node: "yacyreta" },
  { d: "M444 552 C420 574 400 590 372 618", w: 33, node: "itati", flowNode: "yacyreta" },
  { d: "M372 618 C350 640 330 660 306 690", w: 35, node: "paso_patria", flowNode: "yacyreta" },
  { d: "M306 690 C284 714 262 728 240 750", w: 37, node: "paso_patria", flowNode: "yacyreta" },
  // Juntos
  { d: "M240 750 C228 780 230 810 230 850", w: 52, node: "corrientes" },
  { d: "M230 850 C230 890 226 920 222 960", w: 54, node: "corrientes" },
];

// x, y del punto · tx, ty, a: dónde va el texto
const PUNTOS = {
  itaipu: { x: 576, y: 300, tx: 524, ty: 278, a: "end" },
  iguazu: { x: 668, y: 360, tx: 752, ty: 414, a: "end" },
  posadas: { x: 516, y: 484, tx: 550, ty: 486, a: "start" },
  yacyreta: { x: 444, y: 552, tx: 498, ty: 566, a: "start" },
  itati: { x: 372, y: 618, tx: 412, ty: 642, a: "start" },
  paso_patria: { x: 306, y: 690, tx: 350, ty: 720, a: "start" },
  asuncion: { x: 146, y: 330, tx: 176, ty: 300, a: "start" },
  clorinda: { x: 156, y: 440, tx: 190, ty: 426, a: "start" },
  formosa: { x: 172, y: 550, tx: 204, ty: 530, a: "start" },
  confluencia: { x: 240, y: 750, tx: 186, ty: 756, a: "end" },
  corrientes: { x: 230, y: 850, tx: 284, ty: 838, a: "start" },
};
