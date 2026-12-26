# Verificación del catálogo de clásicos

Generado por `backend/verificar_catalogo.py` el 2026-12-25 contra Open Library.

Después se corrigieron 8 libros, y cada uno se volvió a verificar con la misma función, también el 2026-12-25:

- **Libros 76, 80, 149, 159 y 183:** su ISBN-10 pasó a ISBN-13. Es la misma edición.
- **Libros 15, 53 y 188:** cambiaron a otra edición en español con editorial registrada. Antes decían "Sin editorial registrada".
  La editorial de Flores para Algernon (Ediciones SM) sale de la otra ficha que Open Library tiene con el mismo
  ISBN ([OL23089243M](https://openlibrary.org/books/OL23089243M)), porque la ficha a la que lleva el ISBN no la registra.

El 2026-12-26 se revisaron los libros que podían ser solo una parte de la obra (un tomo, una selección o una
antología) y se cambió la edición de 8. Cada una se verificó con la misma función, y en todas se revisaron las páginas
y la portada:

- **69, Don Quijote de la Mancha:** la edición de El Sol (159 páginas) era solo un volumen. Ahora es la del IV
  Centenario de la Real Academia Española (Alfaguara, 1249 páginas).
- **106, Los viajes de Gulliver:** de Edival (203 páginas; su ficha junta cuatro ISBN en dos pares, lo que suele indicar dos tomos) a
  Cátedra, Letras Universales (578 páginas).
- **112, Moby Dick:** de una edición juvenil de Panamericana a Penguin Clásicos (697 páginas, traducción de Enrique
  Pezzoni).
- **120, Los hermanos Karamázov:** de Grupo Editorial Tomo (399 páginas) a Cátedra, Letras Universales (1117 páginas).
- **121, Ana Karenina:** de Edimat (424 páginas) a Ediciones B (1023 páginas).
- **123, Los miserables:** de Booket (la ficha no dice cuántas páginas tiene) a Losada, Grandes Clásicos (1184 páginas
  en un tomo).
- **148, Poema de mio Cid:** de una selección de Santillana a la edición de José Jesús de Bustos Tovar (Alianza, 329
  páginas).
- **178, Fausto:** de Océano (la ficha no dice si trae la segunda parte) a Cátedra, Letras Universales (448 páginas,
  con las dos partes).

**169, Hojas de hierba, se quedó como estaba.** La edición actual es una antología bilingüe (171 páginas), no la obra
completa. Hay ediciones completas en español (Galaxia Gutenberg, ISBN 9788416072620 y 9788417747367; Visor Libros,
ISBN 9788475221069), pero sus fichas de Open Library no están marcadas en español, así que no pasan esta verificación.

- Libros en `backend/datos/catalogo_clasicos.json`: **200**
- Edición verificada (el ISBN existe, es la edición anotada, está en español y el título coincide): **200**
- Con portada en la Covers API: **186** (los demás muestran el marcador de posición)

Las categorías y los niveles de lectura no vienen de Open Library: los asignamos nosotros.

| # | Libro | Autor | ISBN | Edición en Open Library | Verificación | Portada |
|---|---|---|---|---|---|---|
| 1 | Pedro Páramo | Juan Rulfo | 9788437502267 | [OL21626163M](https://openlibrary.org/books/OL21626163M) | verificada | sí |
| 2 | El llano en llamas | Juan Rulfo | 9789681602079 | [OL9172339M](https://openlibrary.org/books/OL9172339M) | verificada | sí |
| 3 | Los recuerdos del porvenir | Elena Garro | 9789682705670 | [OL9173585M](https://openlibrary.org/books/OL9173585M) | verificada | sí |
| 4 | El hobbit | J. R. R. Tolkien | 9788445076736 | [OL31935416M](https://openlibrary.org/books/OL31935416M) | verificada | sí |
| 5 | La Comunidad del Anillo | J. R. R. Tolkien | 9788445071403 | [OL9131874M](https://openlibrary.org/books/OL9131874M) | verificada | sí |
| 6 | Las dos torres | J. R. R. Tolkien | 9788445070345 | [OL9131847M](https://openlibrary.org/books/OL9131847M) | verificada | sí |
| 7 | El retorno del rey | J. R. R. Tolkien | 9788445071779 | [OL9131887M](https://openlibrary.org/books/OL9131887M) | verificada | sí |
| 8 | El Silmarillion | J. R. R. Tolkien | 9788445013984 | [OL47181063M](https://openlibrary.org/books/OL47181063M) | verificada | sí |
| 9 | El sobrino del mago | C. S. Lewis | 9788467215083 | [OL62695007M](https://openlibrary.org/books/OL62695007M) | verificada | sí |
| 10 | El león, la bruja y el armario | C. S. Lewis | 9788408057031 | [OL9116329M](https://openlibrary.org/books/OL9116329M) | verificada | sí |
| 11 | El caballo y el muchacho | C. S. Lewis | 9789703703661 | [OL13152207M](https://openlibrary.org/books/OL13152207M) | verificada | sí |
| 12 | El príncipe Caspian | C. S. Lewis | 9788408059288 | [OL9466927M](https://openlibrary.org/books/OL9466927M) | verificada | sí |
| 13 | La travesía del Viajero del Alba | C. S. Lewis | 9788408059295 | [OL9443592M](https://openlibrary.org/books/OL9443592M) | verificada | sí |
| 14 | La silla de plata | C. S. Lewis | 9788408059998 | [OL9744465M](https://openlibrary.org/books/OL9744465M) | verificada | sí |
| 15 | La última batalla | C. S. Lewis | 9788408062691 | [OL9688423M](https://openlibrary.org/books/OL9688423M) | verificada | sí |
| 16 | Harry Potter y la piedra filosofal | J. K. Rowling | 9788478885619 | [OL38565767M](https://openlibrary.org/books/OL38565767M) | verificada | sí |
| 17 | Harry Potter y la cámara secreta | J. K. Rowling | 9788498386592 | [OL61067975M](https://openlibrary.org/books/OL61067975M) | verificada | sí |
| 18 | Harry Potter y el prisionero de Azkaban | J. K. Rowling | 9788478885633 | [OL61068558M](https://openlibrary.org/books/OL61068558M) | verificada | sí |
| 19 | Harry Potter y el cáliz de fuego | J. K. Rowling | 9788498380200 | [OL9155299M](https://openlibrary.org/books/OL9155299M) | verificada | sí |
| 20 | Harry Potter y la Orden del Fénix | J. K. Rowling | 9788498384468 | [OL26372640M](https://openlibrary.org/books/OL26372640M) | verificada | sí |
| 21 | Harry Potter y el misterio del príncipe | J. K. Rowling | 9788498389289 | [OL34146355M](https://openlibrary.org/books/OL34146355M) | verificada | sí |
| 22 | Harry Potter y las reliquias de la Muerte | J. K. Rowling | 9780606379298 | [OL61068813M](https://openlibrary.org/books/OL61068813M) | verificada | sí |
| 23 | La historia interminable | Michael Ende | 9788422614685 | [OL26204799M](https://openlibrary.org/books/OL26204799M) | verificada | sí |
| 24 | Momo | Michael Ende | 9788466309608 | [OL16355412M](https://openlibrary.org/books/OL16355412M) | verificada | sí |
| 25 | Alicia en el país de las maravillas | Lewis Carroll | 9798713105099 | [OL48285825M](https://openlibrary.org/books/OL48285825M) | verificada | no |
| 26 | Peter Pan | J. M. Barrie | 9788420602806 | [OL51017242M](https://openlibrary.org/books/OL51017242M) | verificada | sí |
| 27 | El maravilloso mago de Oz | L. Frank Baum | 9788439280026 | [OL22899697M](https://openlibrary.org/books/OL22899697M) | verificada | sí |
| 28 | Un mago de Terramar | Ursula K. Le Guin | 9788445012093 | [OL36682027M](https://openlibrary.org/books/OL36682027M) | verificada | sí |
| 29 | El principito | Antoine de Saint-Exupéry | 9789877514308 | [OL29819040M](https://openlibrary.org/books/OL29819040M) | verificada | sí |
| 30 | Charlie y la fábrica de chocolate | Roald Dahl | 9788420447711 | [OL39480967M](https://openlibrary.org/books/OL39480967M) | verificada | sí |
| 31 | Coraline | Neil Gaiman | 9788418637032 | [OL35207677M](https://openlibrary.org/books/OL35207677M) | verificada | sí |
| 32 | Percy Jackson y el ladrón del rayo | Rick Riordan | 9788498382365 | [OL25440625M](https://openlibrary.org/books/OL25440625M) | verificada | sí |
| 33 | Luces del norte | Philip Pullman | 9788466636223 | [OL13275751M](https://openlibrary.org/books/OL13275751M) | verificada | sí |
| 34 | Eragon | Christopher Paolini | 9788496284449 | [OL9153798M](https://openlibrary.org/books/OL9153798M) | verificada | sí |
| 35 | El nombre del viento | Patrick Rothfuss | 9789506441746 | [OL35632564M](https://openlibrary.org/books/OL35632564M) | verificada | sí |
| 36 | Viaje al centro de la Tierra | Julio Verne | 9781583487808 | [OL9413420M](https://openlibrary.org/books/OL9413420M) | verificada | sí |
| 37 | Veinte mil leguas de viaje submarino | Julio Verne | 9788420617220 | [OL13191431M](https://openlibrary.org/books/OL13191431M) | verificada | sí |
| 38 | La máquina del tiempo | H. G. Wells | 9788415988762 | [OL39200420M](https://openlibrary.org/books/OL39200420M) | verificada | sí |
| 39 | La guerra de los mundos | H. G. Wells | 9788408059226 | [OL9116348M](https://openlibrary.org/books/OL9116348M) | verificada | sí |
| 40 | Fahrenheit 451 | Ray Bradbury | 9788401421105 | [OL32062901M](https://openlibrary.org/books/OL32062901M) | verificada | sí |
| 41 | 1984 | George Orwell | 9788419260154 | [OL48275650M](https://openlibrary.org/books/OL48275650M) | verificada | sí |
| 42 | Un mundo feliz | Aldous Huxley | 9788437631370 | [OL26426664M](https://openlibrary.org/books/OL26426664M) | verificada | sí |
| 43 | Yo, robot | Isaac Asimov | 9788435015745 | [OL9129665M](https://openlibrary.org/books/OL9129665M) | verificada | sí |
| 44 | Fundación | Isaac Asimov | 9788401929212 | [OL50522332M](https://openlibrary.org/books/OL50522332M) | verificada | sí |
| 45 | Dune | Frank Herbert | 9788466363402 | [OL50732450M](https://openlibrary.org/books/OL50732450M) | verificada | sí |
| 46 | ¿Sueñan los androides con ovejas eléctricas? | Philip K. Dick | 9788437634555 | [OL26510968M](https://openlibrary.org/books/OL26510968M) | verificada | sí |
| 47 | El juego de Ender | Orson Scott Card | 9788498720068 | [OL26197230M](https://openlibrary.org/books/OL26197230M) | verificada | sí |
| 48 | La mano izquierda de la oscuridad | Ursula K. Le Guin | 9788445076781 | [OL47362576M](https://openlibrary.org/books/OL47362576M) | verificada | sí |
| 49 | Los juegos del hambre | Suzanne Collins | 9788498675399 | [OL39475933M](https://openlibrary.org/books/OL39475933M) | verificada | sí |
| 50 | El dador | Lois Lowry | 9788424192877 | [OL9118674M](https://openlibrary.org/books/OL9118674M) | verificada | sí |
| 51 | Guía del autoestopista galáctico | Douglas Adams | 9788433973108 | [OL42865578M](https://openlibrary.org/books/OL42865578M) | verificada | sí |
| 52 | La invención de Morel | Adolfo Bioy Casares | 9789500426831 | [OL32114260M](https://openlibrary.org/books/OL32114260M) | verificada | sí |
| 53 | Flores para Algernon | Daniel Keyes | 9788467503487 | [OL13276657M](https://openlibrary.org/books/OL13276657M) | verificada | sí |
| 54 | Frankenstein | Mary Shelley | 9788445019795 | [OL62694929M](https://openlibrary.org/books/OL62694929M) | verificada | sí |
| 55 | Drácula | Bram Stoker | 9788401492006 | [OL28177146M](https://openlibrary.org/books/OL28177146M) | verificada | sí |
| 56 | El extraño caso del Dr. Jekyll y Mr. Hyde | Robert Louis Stevenson | 9786077200017 | [OL37752176M](https://openlibrary.org/books/OL37752176M) | verificada | sí |
| 57 | Narraciones extraordinarias | Edgar Allan Poe | 9789871165124 | [OL9199607M](https://openlibrary.org/books/OL9199607M) | verificada | sí |
| 58 | El fantasma de Canterville | Oscar Wilde | 9788420646114 | [OL13192239M](https://openlibrary.org/books/OL13192239M) | verificada | sí |
| 59 | El sabueso de los Baskerville | Arthur Conan Doyle | 9788420665689 | [OL50530327M](https://openlibrary.org/books/OL50530327M) | verificada | sí |
| 60 | Asesinato en el Orient Express | Agatha Christie | 9788478712090 | [OL9142141M](https://openlibrary.org/books/OL9142141M) | verificada | sí |
| 61 | Diez negritos | Agatha Christie | 9789504916093 | [OL37823892M](https://openlibrary.org/books/OL37823892M) | verificada | sí |
| 62 | El nombre de la rosa | Umberto Eco | 9789872060954 | [OL9199745M](https://openlibrary.org/books/OL9199745M) | verificada | sí |
| 63 | Otra vuelta de tuerca | Henry James | 9788478447039 | [OL28941218M](https://openlibrary.org/books/OL28941218M) | verificada | no |
| 64 | El fantasma de la ópera | Gaston Leroux | 9788423970780 | [OL13219684M](https://openlibrary.org/books/OL13219684M) | verificada | sí |
| 65 | Rebeca | Daphne du Maurier | 9788401462726 | [OL22931953M](https://openlibrary.org/books/OL22931953M) | verificada | no |
| 66 | Aura | Carlos Fuentes | 9780374511715 | [OL5184301M](https://openlibrary.org/books/OL5184301M) | verificada | sí |
| 67 | Cuentos de amor, de locura y de muerte | Horacio Quiroga | 9789509956940 | [OL13003633M](https://openlibrary.org/books/OL13003633M) | verificada | sí |
| 68 | La sombra del viento | Carlos Ruiz Zafón | 9788408163435 | [OL37070014M](https://openlibrary.org/books/OL37070014M) | verificada | sí |
| 69 | Don Quijote de la Mancha | Miguel de Cervantes | 9788420467283 | [OL25416862M](https://openlibrary.org/books/OL25416862M) | verificada | sí |
| 70 | Lazarillo de Tormes | Anónimo | 9789871165063 | [OL13196664M](https://openlibrary.org/books/OL13196664M) | verificada | sí |
| 71 | El conde Lucanor | Don Juan Manuel | 9788421618615 | [OL13217622M](https://openlibrary.org/books/OL13217622M) | verificada | sí |
| 72 | La vida del Buscón | Francisco de Quevedo | 9788412186444 | [OL51162224M](https://openlibrary.org/books/OL51162224M) | verificada | sí |
| 73 | Marianela | Benito Pérez Galdós | 9788497130202 | [OL9546231M](https://openlibrary.org/books/OL9546231M) | verificada | sí |
| 74 | La Regenta | Leopoldo Alas «Clarín» | 9788467033656 | [OL47440147M](https://openlibrary.org/books/OL47440147M) | verificada | sí |
| 75 | San Manuel Bueno, mártir | Miguel de Unamuno | 9788423995882 | [OL47736875M](https://openlibrary.org/books/OL47736875M) | verificada | sí |
| 76 | La familia de Pascual Duarte | Camilo José Cela | 9788423307326 | [OL48577274M](https://openlibrary.org/books/OL48577274M) | verificada | sí |
| 77 | Nada | Carmen Laforet | 9780812977714 | [OL8021222M](https://openlibrary.org/books/OL8021222M) | verificada | sí |
| 78 | El camino | Miguel Delibes | 9788420406725 | [OL43244684M](https://openlibrary.org/books/OL43244684M) | verificada | sí |
| 79 | El capitán Alatriste | Arturo Pérez-Reverte | 9788466328449 | [OL34015199M](https://openlibrary.org/books/OL34015199M) | verificada | sí |
| 80 | Manolito Gafotas | Elvira Lindo | 9788420448565 | [OL25895659M](https://openlibrary.org/books/OL25895659M) | verificada | sí |
| 81 | Soldados de Salamina | Javier Cercas | 9788437637242 | [OL26381269M](https://openlibrary.org/books/OL26381269M) | verificada | sí |
| 82 | La muerte de Artemio Cruz | Carlos Fuentes | 9789681609726 | [OL18378907M](https://openlibrary.org/books/OL18378907M) | verificada | sí |
| 83 | Los de abajo | Mariano Azuela | 9780245519192 | [OL18923539M](https://openlibrary.org/books/OL18923539M) | verificada | sí |
| 84 | Como agua para chocolate | Laura Esquivel | 9789684061408 | [OL1677633M](https://openlibrary.org/books/OL1677633M) | verificada | sí |
| 85 | Las batallas en el desierto | José Emilio Pacheco | 9789684110526 | [OL9174271M](https://openlibrary.org/books/OL9174271M) | verificada | sí |
| 86 | Arráncame la vida | Ángeles Mastretta | 9780679761006 | [OL11129238M](https://openlibrary.org/books/OL11129238M) | verificada | sí |
| 87 | Confabulario | Juan José Arreola | 9789682700705 | [OL2660722M](https://openlibrary.org/books/OL2660722M) | verificada | sí |
| 88 | Balún Canán | Rosario Castellanos | 9789681607296 | [OL9172379M](https://openlibrary.org/books/OL9172379M) | verificada | sí |
| 89 | Los detectives salvajes | Roberto Bolaño | 9788433966636 | [OL9129009M](https://openlibrary.org/books/OL9129009M) | verificada | sí |
| 90 | Cien años de soledad | Gabriel García Márquez | 9788420471839 | [OL9116617M](https://openlibrary.org/books/OL9116617M) | verificada | sí |
| 91 | Crónica de una muerte anunciada | Gabriel García Márquez | 9788497592437 | [OL22146839M](https://openlibrary.org/books/OL22146839M) | verificada | sí |
| 92 | Relato de un náufrago | Gabriel García Márquez | 9789580436447 | [OL9614312M](https://openlibrary.org/books/OL9614312M) | verificada | sí |
| 93 | Ficciones | Jorge Luis Borges | 9789500428446 | [OL47800257M](https://openlibrary.org/books/OL47800257M) | verificada | sí |
| 94 | El Aleph | Jorge Luis Borges | 9788495594112 | [OL37789016M](https://openlibrary.org/books/OL37789016M) | verificada | sí |
| 95 | Rayuela | Julio Cortázar | 9789681902001 | [OL47684105M](https://openlibrary.org/books/OL47684105M) | verificada | sí |
| 96 | Bestiario | Julio Cortázar | 9788466331845 | [OL26899023M](https://openlibrary.org/books/OL26899023M) | verificada | sí |
| 97 | La ciudad y los perros | Mario Vargas Llosa | 9788432220630 | [OL12986660M](https://openlibrary.org/books/OL12986660M) | verificada | sí |
| 98 | El túnel | Ernesto Sabato | 9789686941210 | [OL40216772M](https://openlibrary.org/books/OL40216772M) | verificada | sí |
| 99 | La casa de los espíritus | Isabel Allende | 9789586392297 | [OL42985904M](https://openlibrary.org/books/OL42985904M) | verificada | sí |
| 100 | Doña Bárbara | Rómulo Gallegos | 9780307472304 | [OL17101420M](https://openlibrary.org/books/OL17101420M) | verificada | sí |
| 101 | Cuentos de la selva | Horacio Quiroga | 9789806423862 | [OL13166878M](https://openlibrary.org/books/OL13166878M) | verificada | sí |
| 102 | El señor presidente | Miguel Ángel Asturias | 9788420454436 | [OL30203671M](https://openlibrary.org/books/OL30203671M) | verificada | sí |
| 103 | El reino de este mundo | Alejo Carpentier | 9786074571240 | [OL26326956M](https://openlibrary.org/books/OL26326956M) | verificada | sí |
| 104 | La tregua | Mario Benedetti | 9789707311169 | [OL9179755M](https://openlibrary.org/books/OL9179755M) | verificada | sí |
| 105 | Robinson Crusoe | Daniel Defoe | 9788447303199 | [OL32836836M](https://openlibrary.org/books/OL32836836M) | verificada | sí |
| 106 | Los viajes de Gulliver | Jonathan Swift | 9788437610948 | [OL13241750M](https://openlibrary.org/books/OL13241750M) | verificada | sí |
| 107 | Orgullo y prejuicio | Jane Austen | 9788490702383 | [OL34892003M](https://openlibrary.org/books/OL34892003M) | verificada | sí |
| 108 | Jane Eyre | Charlotte Brontë | 9788437614496 | [OL60467101M](https://openlibrary.org/books/OL60467101M) | verificada | sí |
| 109 | Oliver Twist | Charles Dickens | 9788491040958 | [OL27934802M](https://openlibrary.org/books/OL27934802M) | verificada | sí |
| 110 | Canción de Navidad | Charles Dickens | 9788431628109 | [OL9345112M](https://openlibrary.org/books/OL9345112M) | verificada | sí |
| 111 | Mujercitas | Louisa May Alcott | 9788491050476 | [OL28822667M](https://openlibrary.org/books/OL28822667M) | verificada | sí |
| 112 | Moby Dick | Herman Melville | 9788491050209 | [OL27233265M](https://openlibrary.org/books/OL27233265M) | verificada | sí |
| 113 | Las aventuras de Tom Sawyer | Mark Twain | 9789685146470 | [OL37736704M](https://openlibrary.org/books/OL37736704M) | verificada | sí |
| 114 | El gran Gatsby | F. Scott Fitzgerald | 9789977584102 | [OL27978955M](https://openlibrary.org/books/OL27978955M) | verificada | sí |
| 115 | Matar a un ruiseñor | Harper Lee | 9788484508557 | [OL60438323M](https://openlibrary.org/books/OL60438323M) | verificada | sí |
| 116 | El guardián entre el centeno | J. D. Salinger | 9788420634098 | [OL59887262M](https://openlibrary.org/books/OL59887262M) | verificada | sí |
| 117 | De ratones y hombres | John Steinbeck | 9788435018630 | [OL26419075M](https://openlibrary.org/books/OL26419075M) | verificada | sí |
| 118 | La perla | John Steinbeck | 9789509009004 | [OL9139635M](https://openlibrary.org/books/OL9139635M) | verificada | sí |
| 119 | El viejo y el mar | Ernest Hemingway | 9788432033568 | [OL37829055M](https://openlibrary.org/books/OL37829055M) | verificada | sí |
| 120 | Los hermanos Karamázov | Fiódor Dostoievski | 9788437606385 | [OL59504329M](https://openlibrary.org/books/OL59504329M) | verificada | sí |
| 121 | Ana Karenina | León Tolstói | 9788440677686 | [OL60289896M](https://openlibrary.org/books/OL60289896M) | verificada | sí |
| 122 | Madame Bovary | Gustave Flaubert | 9788484035817 | [OL13323173M](https://openlibrary.org/books/OL13323173M) | verificada | sí |
| 123 | Los miserables | Victor Hugo | 9789500393829 | [OL12952767M](https://openlibrary.org/books/OL12952767M) | verificada | sí |
| 124 | El conde de Montecristo | Alejandro Dumas | 9788466307383 | [OL9133978M](https://openlibrary.org/books/OL9133978M) | verificada | sí |
| 125 | Los tres mosqueteros | Alejandro Dumas | 9788419087867 | [OL60549090M](https://openlibrary.org/books/OL60549090M) | verificada | sí |
| 126 | La metamorfosis | Franz Kafka | 9798507494323 | [OL48899749M](https://openlibrary.org/books/OL48899749M) | verificada | no |
| 127 | El proceso | Franz Kafka | 9788497592819 | [OL13361998M](https://openlibrary.org/books/OL13361998M) | verificada | sí |
| 128 | La peste | Albert Camus | 9789684460188 | [OL22901139M](https://openlibrary.org/books/OL22901139M) | verificada | sí |
| 129 | Siddhartha | Hermann Hesse | 9789586392938 | [OL32141820M](https://openlibrary.org/books/OL32141820M) | verificada | sí |
| 130 | Sin novedad en el frente | Erich Maria Remarque | 9789700709376 | [OL32142143M](https://openlibrary.org/books/OL32142143M) | verificada | sí |
| 131 | El diario de Ana Frank | Ana Frank | 9781681653655 | [OL40296399M](https://openlibrary.org/books/OL40296399M) | verificada | sí |
| 132 | El niño con el pijama de rayas | John Boyne | 9788498380798 | [OL23123079M](https://openlibrary.org/books/OL23123079M) | verificada | sí |
| 133 | La ladrona de libros | Markus Zusak | 9788499088075 | [OL62696129M](https://openlibrary.org/books/OL62696129M) | verificada | sí |
| 134 | El señor de las moscas | William Golding | 9788420666570 | [OL9117526M](https://openlibrary.org/books/OL9117526M) | verificada | sí |
| 135 | La isla del tesoro | Robert Louis Stevenson | 9788491056034 | [OL63896389M](https://openlibrary.org/books/OL63896389M) | verificada | sí |
| 136 | El libro de la selva | Rudyard Kipling | 9788425202391 | [OL13222582M](https://openlibrary.org/books/OL13222582M) | verificada | sí |
| 137 | Colmillo blanco | Jack London | 9788423990306 | [OL13219863M](https://openlibrary.org/books/OL13219863M) | verificada | sí |
| 138 | El corazón de las tinieblas | Joseph Conrad | 9788426401014 | [OL13225911M](https://openlibrary.org/books/OL13225911M) | verificada | sí |
| 139 | El perfume | Patrick Süskind | 9788447300013 | [OL29488916M](https://openlibrary.org/books/OL29488916M) | verificada | sí |
| 140 | El alquimista | Paulo Coelho | 9789700512471 | [OL9178260M](https://openlibrary.org/books/OL9178260M) | verificada | sí |
| 141 | Ensayo sobre la ceguera | José Saramago | 9788495501073 | [OL9153039M](https://openlibrary.org/books/OL9153039M) | verificada | sí |
| 142 | Heidi | Johanna Spyri | 9788402086952 | [OL13187978M](https://openlibrary.org/books/OL13187978M) | verificada | no |
| 143 | Ana de las Tejas Verdes | Lucy Maud Montgomery | 9788418128950 | [OL37861774M](https://openlibrary.org/books/OL37861774M) | verificada | sí |
| 144 | La vuelta al mundo en ochenta días | Julio Verne | 9788447148561 | [OL38240150M](https://openlibrary.org/books/OL38240150M) | verificada | sí |
| 145 | El retrato de Dorian Gray | Oscar Wilde | 9786073117364 | [OL44781670M](https://openlibrary.org/books/OL44781670M) | verificada | sí |
| 146 | Rebelión en la granja | George Orwell | 9786070782633 | [OL37622878M](https://openlibrary.org/books/OL37622878M) | verificada | sí |
| 147 | El mundo de Sofía | Jostein Gaarder | 9788498414516 | [OL25894903M](https://openlibrary.org/books/OL25894903M) | verificada | sí |
| 148 | Poema de mio Cid | Anónimo | 9788420659497 | [OL13192631M](https://openlibrary.org/books/OL13192631M) | verificada | sí |
| 149 | Coplas por la muerte de su padre | Jorge Manrique | 9788470394171 | [OL1825181M](https://openlibrary.org/books/OL1825181M) | verificada | sí |
| 150 | Rimas y leyendas | Gustavo Adolfo Bécquer | 9788423900039 | [OL35352451M](https://openlibrary.org/books/OL35352451M) | verificada | sí |
| 151 | Campos de Castilla | Antonio Machado | 9788496932746 | [OL30726955M](https://openlibrary.org/books/OL30726955M) | verificada | no |
| 152 | Romancero gitano | Federico García Lorca | 9788417079338 | [OL47117314M](https://openlibrary.org/books/OL47117314M) | verificada | sí |
| 153 | Platero y yo | Juan Ramón Jiménez | 9789807716031 | [OL60565319M](https://openlibrary.org/books/OL60565319M) | verificada | sí |
| 154 | Veinte poemas de amor y una canción desesperada | Pablo Neruda | 9789706271877 | [OL33336303M](https://openlibrary.org/books/OL33336303M) | verificada | sí |
| 155 | Canto general | Pablo Neruda | 9781400099641 | [OL8364671M](https://openlibrary.org/books/OL8364671M) | verificada | sí |
| 156 | Desolación | Gabriela Mistral | 9789684341449 | [OL2822647M](https://openlibrary.org/books/OL2822647M) | verificada | no |
| 157 | Azul | Rubén Darío | 9781539785385 | [OL55947567M](https://openlibrary.org/books/OL55947567M) | verificada | no |
| 158 | Los heraldos negros | César Vallejo | 9788479790295 | [OL829170M](https://openlibrary.org/books/OL829170M) | verificada | sí |
| 159 | Piedra de sol | Octavio Paz | 9788439702146 | [OL98096M](https://openlibrary.org/books/OL98096M) | verificada | no |
| 160 | Muerte sin fin | José Gorostiza | 9786074551174 | [OL30471857M](https://openlibrary.org/books/OL30471857M) | verificada | no |
| 161 | Nuevo recuento de poemas | Jaime Sabines | 9789682700910 | [OL14635996M](https://openlibrary.org/books/OL14635996M) | verificada | sí |
| 162 | Versos sencillos | José Martí | 9781558852181 | [OL675972M](https://openlibrary.org/books/OL675972M) | verificada | sí |
| 163 | Martín Fierro | José Hernández | 9788496290020 | [OL9153806M](https://openlibrary.org/books/OL9153806M) | verificada | sí |
| 164 | El rayo que no cesa | Miguel Hernández | 9788495498519 | [OL3755017M](https://openlibrary.org/books/OL3755017M) | verificada | no |
| 165 | Altazor | Vicente Huidobro | 9788470530913 | [OL5137558M](https://openlibrary.org/books/OL5137558M) | verificada | sí |
| 166 | Primero sueño | Sor Juana Inés de la Cruz | 9789500306263 | [OL12952309M](https://openlibrary.org/books/OL12952309M) | verificada | sí |
| 167 | La Ilíada | Homero | 9798742809807 | [OL34286473M](https://openlibrary.org/books/OL34286473M) | verificada | no |
| 168 | La Divina Comedia | Dante Alighieri | 9780847703869 | [OL8246806M](https://openlibrary.org/books/OL8246806M) | verificada | sí |
| 169 | Hojas de hierba | Walt Whitman | 9788491816966 | [OL49352994M](https://openlibrary.org/books/OL49352994M) | verificada | sí |
| 170 | Las flores del mal | Charles Baudelaire | 9789706665669 | [OL26265701M](https://openlibrary.org/books/OL26265701M) | verificada | sí |
| 171 | El profeta | Khalil Gibran | 9788484034117 | [OL9145666M](https://openlibrary.org/books/OL9145666M) | verificada | sí |
| 172 | Edipo rey | Sófocles | 9789561115552 | [OL9149140M](https://openlibrary.org/books/OL9149140M) | verificada | sí |
| 173 | Antígona | Sófocles | 9789871139217 | [OL13196376M](https://openlibrary.org/books/OL13196376M) | verificada | sí |
| 174 | Hamlet | William Shakespeare | 9788494773440 | [OL47332704M](https://openlibrary.org/books/OL47332704M) | verificada | sí |
| 175 | Romeo y Julieta | William Shakespeare | 9789930947821 | [OL60558832M](https://openlibrary.org/books/OL60558832M) | verificada | sí |
| 176 | Macbeth | William Shakespeare | 9788491050421 | [OL34008810M](https://openlibrary.org/books/OL34008810M) | verificada | no |
| 177 | El avaro | Molière | 9789871165179 | [OL13196669M](https://openlibrary.org/books/OL13196669M) | verificada | sí |
| 178 | Fausto | Johann Wolfgang von Goethe | 9788437606774 | [OL9130255M](https://openlibrary.org/books/OL9130255M) | verificada | sí |
| 179 | Casa de muñecas | Henrik Ibsen | 9788497647045 | [OL9154760M](https://openlibrary.org/books/OL9154760M) | verificada | sí |
| 180 | Esperando a Godot | Samuel Beckett | 9789509779792 | [OL9336203M](https://openlibrary.org/books/OL9336203M) | verificada | sí |
| 181 | La muerte de un viajante | Arthur Miller | 9788483107072 | [OL13321796M](https://openlibrary.org/books/OL13321796M) | verificada | sí |
| 182 | La importancia de llamarse Ernesto | Oscar Wilde | 9789684324817 | [OL13122006M](https://openlibrary.org/books/OL13122006M) | verificada | sí |
| 183 | La Celestina | Fernando de Rojas | 9780856683442 | [OL2108456M](https://openlibrary.org/books/OL2108456M) | verificada | sí |
| 184 | Fuenteovejuna | Lope de Vega | 9789681505004 | [OL30545543M](https://openlibrary.org/books/OL30545543M) | verificada | sí |
| 185 | La vida es sueño | Pedro Calderón de la Barca | 9788422626435 | [OL58032831M](https://openlibrary.org/books/OL58032831M) | verificada | sí |
| 186 | El burlador de Sevilla | Tirso de Molina | 9788470397738 | [OL317343M](https://openlibrary.org/books/OL317343M) | verificada | sí |
| 187 | Don Juan Tenorio | José Zorrilla | 9788416169887 | [OL35738990M](https://openlibrary.org/books/OL35738990M) | verificada | sí |
| 188 | El sí de las niñas | Leandro Fernández de Moratín | 9788437620237 | [OL9130603M](https://openlibrary.org/books/OL9130603M) | verificada | sí |
| 189 | Luces de bohemia | Ramón del Valle-Inclán | 9788423918010 | [OL25448102M](https://openlibrary.org/books/OL25448102M) | verificada | sí |
| 190 | Bodas de sangre | Federico García Lorca | 9781589770874 | [OL39203840M](https://openlibrary.org/books/OL39203840M) | verificada | sí |
| 191 | La casa de Bernarda Alba | Federico García Lorca | 9780413724700 | [OL7480244M](https://openlibrary.org/books/OL7480244M) | verificada | sí |
| 192 | Historia de una escalera | Antonio Buero Vallejo | 9788467033281 | [OL25552190M](https://openlibrary.org/books/OL25552190M) | verificada | sí |
| 193 | El gesticulador | Rodolfo Usigli | 9788437621739 | [OL3469909M](https://openlibrary.org/books/OL3469909M) | verificada | sí |
| 194 | El laberinto de la soledad | Octavio Paz | 9788437501789 | [OL13241483M](https://openlibrary.org/books/OL13241483M) | verificada | sí |
| 195 | La noche de Tlatelolco | Elena Poniatowska | 9789684112209 | [OL5742052M](https://openlibrary.org/books/OL5742052M) | verificada | sí |
| 196 | Las venas abiertas de América Latina | Eduardo Galeano | 9789682319006 | [OL9173382M](https://openlibrary.org/books/OL9173382M) | verificada | sí |
| 197 | Una habitación propia | Virginia Woolf | 9788466357487 | [OL42339630M](https://openlibrary.org/books/OL42339630M) | verificada | no |
| 198 | Cartas a un joven poeta | Rainer Maria Rilke | 9788477205111 | [OL13308404M](https://openlibrary.org/books/OL13308404M) | verificada | sí |
| 199 | El príncipe | Nicolás Maquiavelo | 9789806423367 | [OL51153409M](https://openlibrary.org/books/OL51153409M) | verificada | sí |
| 200 | Apología de Sócrates | Platón | 9789562915540 | [OL13057578M](https://openlibrary.org/books/OL13057578M) | verificada | sí |
