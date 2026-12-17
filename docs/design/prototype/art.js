// A small exhibition for interaction tests. The institutions host the preview files.
const sections = ['painting', 'photography', 'space'];
const works = [];

function exhibit(id, section, artist, date, ratio, title, caption, image, source, credit) {
  works.push({ id, section, artist, date, ratio, title, caption, image, source, credit });
}

function museum(id, section, artist, date, ratio, title, caption) {
  exhibit(
    id,
    section,
    artist,
    date,
    ratio,
    title,
    caption,
    'https://openaccess-cdn.clevelandart.org/' + id + '/' + id + '_web.jpg',
    'https://www.clevelandart.org/art/' + id,
    'Cleveland Museum of Art · CC0',
  );
}

function space(id, slug, credit, ratio, title, caption) {
  exhibit(
    id,
    'space',
    credit,
    '',
    ratio,
    title,
    caption,
    'https://images-assets.nasa.gov/image/' + id + '/' + id + '~medium.jpg',
    'https://science.nasa.gov/photojournal/' + slug + '/',
    credit,
  );
}

exhibit(
  '436535',
  'painting',
  'Vincent van Gogh',
  '1889',
  599 / 477,
  'Wheat Field with Cypresses|Пшеничное поле с кипарисами|Trigal con cipreses|Camp de blat amb xiprers',
  'The cypresses hold their ground as the wheat, the mountains and even the clouds seem to sway in the wind.|Тёмные кипарисы замерли на краю поля. Вокруг них колышется золотая пшеница, и даже горы и облака словно подхвачены ветром.|Los cipreses se mantienen firmes mientras el trigo, las montañas y hasta las nubes parecen mecerse al viento.|Els xiprers es mantenen ferms mentre el blat, les muntanyes i fins i tot els núvols semblen gronxar-se al vent.',
  'https://images.metmuseum.org/CRDImages/ep/web-large/DP-42549-001.jpg',
  'https://www.metmuseum.org/art/collection/search/436535',
  'The Metropolitan Museum of Art · Public Domain',
);
museum(
  '1990.133',
  'photography',
  'Eadweard J. Muybridge',
  '1872',
  1106 / 893,
  'Valley of the Yosemite, from Rocky Ford|Долина Йосемити со стороны Роки-Форда|El valle de Yosemite desde Rocky Ford|La vall de Yosemite des de Rocky Ford',
  'The river carries the morning light down the valley. In the distance, a slender waterfall catches the eye on the right cliff.|Утренний свет отражается в реке. Вдали, на правой стене долины, едва заметна тонкая нить водопада.|La luz de la mañana se refleja en el río. A lo lejos se dibuja una fina cascada en la pared derecha del valle.|La llum del matí es reflecteix al riu. Al fons es dibuixa una cascada prima a la paret dreta de la vall.',
);
space(
  'PIA24579',
  'godzilla-nebula-imaged-by-spitzer',
  'NASA/JPL-Caltech',
  1,
  'Godzilla Nebula|Туманность Годзилла|Nebulosa de Godzilla|Nebulosa de Godzilla',
  'Infrared light reveals bright knots of dust and a shape that gave the nebula its nickname.|В инфракрасном свете видны яркие скопления пыли. В их очертаниях астрономы разглядели Годзиллу.|En la luz infrarroja se ven nudos de polvo cuya forma dio nombre a la nebulosa.|La llum infraroja revela els nusos de pols que han donat nom a la nebulosa.',
);
museum(
  '1947.196',
  'painting',
  'Claude Monet',
  '1882',
  900 / 664,
  'Low Tide at Pourville|Отлив в Пурвиле|Marea baja en Pourville|Marea baixa a Pourville',
  'The cliff in the distance catches the light. Short strokes of blue and gold break its reflection across the sea.|На дальний утёс падает свет. Короткие синие и золотистые мазки дробят его отражение на воде.|La luz cae sobre el acantilado. Breves pinceladas azules y doradas rompen su reflejo en el mar.|La llum cau sobre el penya-segat. Pinzellades blaves i daurades trenquen el reflex al mar.',
);
museum(
  '1958.31',
  'painting',
  'Vincent van Gogh',
  '1890',
  900 / 897,
  'Adeline Ravoux|Аделина Раву|Adeline Ravoux|Adeline Ravoux',
  'A pale profile emerges from a field of deep blue, framed by a ribbon and a white flower.|На густом синем фоне проступает светлый профиль девушки. Лента и белый цветок обрамляют её лицо.|Sobre un azul intenso asoma un perfil pálido, enmarcado por una cinta y una flor blanca.|Sobre un blau intens apareix un perfil pàl·lid, emmarcat per una cinta i una flor blanca.',
);
museum(
  '1960.81',
  'painting',
  'Claude Monet',
  '1915–1926',
  900 / 419,
  'Water Lilies|Кувшинки|Nenúfares|Nenúfars',
  'The pond stretches beyond the canvas. Patches of light float among the lilies and their reflections.|Пруд уходит за края холста. Среди кувшинок и их отражений на воде плывут пятна света.|El estanque se extiende más allá del lienzo. Manchas de luz flotan entre los nenúfares.|L’estany s’estén més enllà de la tela. Taques de llum suren entre els nenúfars.',
);
museum(
  '1974.47',
  'photography',
  'Eadweard J. Muybridge',
  '1868',
  603 / 893,
  'Yosemite Falls|Йосемитский водопад|Cascadas de Yosemite|Cascades de Yosemite',
  'A white column of water widens into mist before it reaches the rocks. The narrow print emphasizes the drop.|Белая струя превращается в облако брызг у подножия скалы. Узкий вертикальный кадр подчёркивает высоту водопада.|El agua se abre en una nube de gotas al pie de la roca. El encuadre vertical acentúa la altura de la caída.|L’aigua es converteix en un núvol de gotes al peu de la roca. L’enquadrament vertical accentua l’altura del salt.',
);
space(
  'PIA23647',
  'tarantula-nebula-spitzer-3-color-image',
  'NASA/JPL-Caltech',
  16 / 9,
  'Tarantula Nebula|Туманность Тарантул|Nebulosa de la Tarántula|Nebulosa de la Taràntula',
  'The Spitzer telescope traced twisting filaments of dust in this stellar nursery.|Телескоп «Спитцер» запечатлел переплетение пылевых нитей в области рождения звёзд.|El telescopio Spitzer captó filamentos de polvo en esta región de formación estelar.|El telescopi Spitzer va captar filaments de pols en aquesta regió de formació estel·lar.',
);
museum(
  '1941.14',
  'painting',
  'Pierre-Auguste Renoir',
  '1890',
  900 / 654,
  'Roses in a Vase|Розы в вазе|Rosas en un jarrón|Roses en un gerro',
  'The light rests on the pink petals and the rounded shoulder of a green vase.|Свет задержался на розовых лепестках и округлом боку зелёной вазы.|La luz se posa sobre los pétalos y la curva del jarrón verde.|La llum es posa sobre els pètals i la corba del gerro verd.',
);
museum(
  '1916.1044',
  'painting',
  'Claude Monet',
  '1888',
  900 / 640,
  'Gardener’s House at Antibes|Дом садовника в Антибе|La casa del jardinero en Antibes|La casa del jardiner a Antíbol',
  'A pink roof peeks through the orchard. The hills beyond it dissolve into the blue sky.|Сквозь ветви цветущего сада видна розовая крыша. За ней голубые холмы сливаются с небом.|Un tejado rosa asoma entre las ramas. Las colinas se funden con el cielo.|Una teulada rosa treu el cap entre les branques. Els turons es fonen amb el cel.',
);
museum(
  '2019.84',
  'photography',
  'Eugène Atget',
  '1915–1919',
  900 / 701,
  'St. Cloud|Сен-Клу|Saint-Cloud|Saint-Cloud',
  'The curved edge of the pool runs between the trees and their reflections. This print was made years after the photograph.|Дуга бортика отделяет деревья от их отражений в бассейне. Этот отпечаток сделали спустя годы после съёмки.|El borde curvo del estanque separa los árboles de sus reflejos. La copia se hizo años después de la toma.|La vora corba de l’estany separa els arbres dels reflexos. La còpia es va fer anys després de la presa.',
);
space(
  'PIA15658',
  'ngc-7293-the-helix-nebula',
  'NASA/JPL-Caltech',
  1,
  'Helix Nebula|Туманность Улитка|Nebulosa de la Hélice|Nebulosa de l’Hèlix',
  'At the center of the luminous rings lies the remnant of a star.|В центре светящихся колец находится остаток звезды.|En el centro de los anillos luminosos queda el remanente de una estrella.|Al centre dels anells lluminosos hi ha les restes d’una estrella.',
);
museum(
  '1949.541',
  'painting',
  'Albert Bierstadt',
  '1868',
  1263 / 889,
  'Mount Vesuvius at Midnight|Везувий в полночь|El Vesubio a medianoche|El Vesuvi a mitjanit',
  'A line of lava lights the slope. The moon appears through the smoke on the right.|Поток лавы освещает склон. Справа сквозь дым видна луна.|La lava ilumina la ladera. A la derecha asoma la luna entre el humo.|La lava il·lumina el vessant. A la dreta apareix la lluna entre el fum.',
);
museum(
  '1991.35',
  'photography',
  'Édouard Baldus',
  '1852–1853',
  1263 / 839,
  'Notre-Dame, Paris|Собор Парижской Богоматери|Notre-Dame de París|Notre-Dame de París',
  'From across the Seine the two towers seem to touch. A row of arches leads the eye along the side of the cathedral.|С другого берега Сены две башни кажутся почти слитыми. Ряд арок уводит взгляд вдоль бокового фасада собора.|Desde la otra orilla del Sena las torres parecen tocarse. Una fila de arcos recorre el costado de la catedral.|Des de l’altra riba del Sena les torres semblen tocar-se. Una filera d’arcs recorre el lateral de la catedral.',
);
museum(
  '1978.74',
  'painting',
  'George Inness',
  '1875–1877',
  1263 / 834,
  'The Wheat Field|Пшеничное поле|El trigal|El camp de blat',
  'A bright strip of wheat lies under a bank of heavy clouds.|Под тяжёлыми облаками тянется светлая полоса пшеничного поля.|Una franja de trigo brilla bajo una masa de nubes oscuras.|Una franja de blat brilla sota una massa de núvols foscos.',
);
space(
  'PIA04921',
  'andromeda-galaxy',
  'NASA/JPL/California Institute of Technology',
  1,
  'Andromeda Galaxy|Галактика Андромеды|Galaxia de Andrómeda|Galàxia d’Andròmeda',
  'Ultraviolet light outlines the spiral arms of a galaxy seen almost edge-on.|В ультрафиолете отчётливо видны спиральные рукава галактики, повёрнутой к нам почти ребром.|La luz ultravioleta dibuja los brazos de una galaxia vista casi de canto.|La llum ultraviolada dibuixa els braços d’una galàxia vista gairebé de cantell.',
);
