"""Builds music/library.json — the app's music library.

Every track here is an ORIGINAL piece composed by the app's own engine (music/engine.js): this file
holds each track's composition recipe (key, scale, chord progressions, form, melody feel, instruments,
drums) plus its display information and licence record. No samples, no recordings, no third-party
music.

Later, licensed real recordings can be added to library.json without changing app code:
  {"id": "...", "cat": "...", "src": "file", "url": "music/files/xxx.m4a", "bpm": 96, "dur": 154,
   "lic": "<licence id>", ...display fields...}
and a matching record under "licences" (source, licence type, allowed uses, proof, date checked).

Run:  ~/.venvs/phj/bin/python dev/music/build_library.py
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]

CATS = [
    # id, icon, zh, en, ms, what it sounds like (honest: synthesised instruments)
    ('cine', '🎬', '电影史诗', 'Cinematic & Epic', 'Sinematik & Epik',
     ['层层叠加的弦乐、铜管和低鼓，情绪一路推高', 'Layered strings, brass and deep drums that build up', 'Lapisan strings, brass dan dram dalam yang makin memuncak']),
    ('piano', '🎹', '感动钢琴', 'Emotional & Piano', 'Emosi & Piano',
     ['钢琴旋律为主，慢慢加入弦乐', 'Piano melodies first, strings join later', 'Melodi piano, kemudian strings menyertai']),
    ('happy', '😄', '开心轻快', 'Happy & Upbeat', 'Ceria & Rancak',
     ['明亮、会跳的节奏，每首节拍都不一样', 'Bright, bouncy, each with its own rhythm', 'Ceria dan melantun, setiap lagu rentak berbeza']),
    ('lux', '💎', '高级优雅', 'Luxury & Elegant', 'Mewah & Anggun',
     ['柔和和弦、电钢琴和弦乐，适合产品和品牌', 'Soft chords, electric piano and strings for products and brands', 'Kord lembut, piano elektrik dan strings untuk produk']),
    ('folk', '🎸', '木吉他民谣', 'Acoustic & Folk', 'Akustik & Folk',
     ['合成的吉他扫弦和拨弦，自然的节奏', 'Synthesised guitar strums and picking, natural rhythms', 'Petikan gitar sintesis, rentak semula jadi']),
    ('elec', '🎧', '电子现代', 'Electronic & Modern', 'Elektronik & Moden',
     ['不同的鼓点、音色和能量', 'Different beats, textures and energy', 'Rentak, tekstur dan tenaga yang berbeza']),
    ('amb', '🌿', '自然氛围', 'Nature & Ambient', 'Alam & Ambien',
     ['慢、空、有风声水声鸟声（都是合成的）', 'Slow and spacious, with wind, water or birds (all synthesised)', 'Perlahan dan lapang, bunyi angin, air atau burung (sintesis)']),
    ('jazz', '🎷', '爵士 Lounge', 'Jazz & Lounge', 'Jaz & Lounge',
     ['摇摆节奏和七和弦的 Lounge 风格（合成乐器，不是真乐队）', 'Lounge feel with swing and 7th chords (synthesised, not a real band)', 'Gaya lounge dengan swing (sintesis, bukan band sebenar)']),
    ('doc', '🌄', '纪录片励志', 'Documentary & Inspirational', 'Dokumentari & Inspirasi',
     ['稳定向前的节奏，适合讲故事和品牌故事', 'Steady, forward-moving, for stories and brand stories', 'Rentak mantap ke depan, untuk kisah dan jenama']),
    ('class', '🎻', '古典风格', 'Classical Style', 'Gaya Klasik',
     ['用合成弦乐模仿古典的感觉（不是真乐团录音）', 'A classical feel with synthesised strings (not an orchestra recording)', 'Rasa klasik dengan strings sintesis (bukan rakaman orkestra)']),
    ('food', '🍜', '美食生活', 'Food & Lifestyle', 'Makanan & Gaya Hidup',
     ['轻松、有点俏皮，适合美食和日常', 'Relaxed and a little playful, for food and daily life', 'Santai dan sedikit ceria, untuk makanan dan harian']),
    ('trad', '🏮', '东方传统风', 'Traditional & Cultural', 'Tradisional & Budaya',
     ['五声音阶，用合成音色模仿笛子、古筝、二胡的感觉', 'Pentatonic melodies; synthesised sounds in the spirit of flute, zither and erhu', 'Melodi pentatonik; bunyi sintesis bergaya seruling, kecapi dan erhu']),
]

MOODS = {
    'epic': ['壮阔', 'Epic', 'Megah'], 'hopeful': ['充满希望', 'Hopeful', 'Penuh harapan'],
    'tender': ['温柔', 'Tender', 'Lembut'], 'nostalgic': ['怀念', 'Nostalgic', 'Nostalgia'],
    'joyful': ['开心', 'Joyful', 'Gembira'], 'playful': ['俏皮', 'Playful', 'Ceria'],
    'elegant': ['优雅', 'Elegant', 'Anggun'], 'calm': ['平静', 'Calm', 'Tenang'],
    'energetic': ['有活力', 'Energetic', 'Bertenaga'], 'cool': ['酷', 'Cool', 'Bergaya'],
    'romantic': ['浪漫', 'Romantic', 'Romantik'], 'inspiring': ['励志', 'Inspiring', 'Memberi inspirasi'],
    'cozy': ['温馨', 'Cozy', 'Selesa'], 'mysterious': ['神秘', 'Mysterious', 'Misteri'],
    'festive': ['喜庆', 'Festive', 'Meriah'], 'dreamy': ['梦幻', 'Dreamy', 'Seperti mimpi'],
}
TEMPI = {'slow': ['慢', 'Slow', 'Perlahan'], 'mid': ['中速', 'Medium', 'Sederhana'], 'fast': ['快', 'Fast', 'Laju']}

LIC = {
    'gen-own': {
        'type': 'original-generated',
        'holder': 'App-generated (this app\'s own music engine)',
        'source': 'Composed in real time by music/engine.js from the recipe in this file; no samples or recordings',
        'sync': True, 'export': True, 'social': True, 'commercial': True, 'attribution': False,
        'proof': 'music/engine.js + dev/music/build_library.py (git history)',
        'verified': '2026-12-16',
        'note': 'Original work of the app. A melody can still accidentally resemble an existing song; '
                'no fingerprinting against commercial catalogues has been done.',
    },
}


def T(id, cat, zh, en, ms, moods, tags, **r):
    return dict(id=id, cat=cat, n=[zh, en, ms], mood=moods, tags=tags, src='gen', lic='gen-own', **r)


TRACKS = [
    # ---------------- cinematic ----------------
    T('cine_dawn', 'cine', '破晓之前', 'Before Dawn', 'Sebelum Fajar', ['epic', 'hopeful'], ['doc', 'scenery', 'travel', 'nature'],
      bpm=84, key='D', sc='min', form='ABAC', arc='build', feel='slow', feelB='ballad',
      prog={'A': '1 6 3 7', 'B': '6 7 1 5', 'C': '4 6 7 1', 'end': '1'},
      lead='strings', leadB='brass', lead2='brass', comp='piano:arpUp', pad='pad', bass='sub:pedal', drum='cine', riser=True,
      lay={'drum': .7, 'comp': 0, 'lead2': .8}, rev=3.2, wet=.85, endHit='boom'),
    T('cine_horizon', 'cine', '天际线', 'Horizon Line', 'Garis Ufuk', ['epic', 'inspiring'], ['scenery', 'event', 'product', 'doc'],
      bpm=96, key='Eb', sc='maj', form='AABC', arc='build', feel='pop', feelB='slow',
      prog={'A': '1 5 6 4', 'B': '4 5 3 6', 'C': '6 4 1 5'},
      lead='brass', leadB='strings', lead2='strings', comp='strings:pulse', pad='choir', bass='sub:eight', drum='cine', riser=True,
      lay={'drum': .6, 'pad': .7}, rev=2.8, endHit='boom'),
    T('cine_reflect', 'cine', '时光倒影', 'Reflections in Time', 'Bayangan Masa', ['nostalgic', 'tender'], ['emo', 'family', 'doc'],
      bpm=72, key='A', sc='min', form='ABAC', arc='wave', feel='ballad',
      prog={'A': '1 6 3 7', 'B': '4 1 5 6', 'C': '6 4 1 5'},
      lead='piano', leadC='strings', lead2='strings', comp='piano:arpUp', pad='warmpad', bass='softbass:pedal', drum='cine',
      lay={'drum': .85, 'pad': .4}, rev=3, wet=.9),
    T('cine_journey', 'cine', '远行', 'The Long Journey', 'Perjalanan Jauh', ['epic', 'mysterious'], ['scenery', 'travel', 'doc'],
      bpm=104, key='E', sc='dor', form='ABAC', arc='build', feel='pop', feelB='slow', loct=1,
      prog={'A': '1 7 4 1', 'B': '3 4 7 1', 'C': '6 7 1 1'},
      lead='flute', leadB='strings', lead2='strings', comp='strings:pulse', pad='pad', bass='sub:eight', drum='cine', riser=True,
      lay={'drum': .55}, rev=3),
    T('cine_triumph', 'cine', '凯旋', 'Triumph', 'Kemenangan', ['epic', 'energetic'], ['event', 'product', 'reel', 'fitness'],
      bpm=120, key='Bb', sc='maj', form='AABC', arc='build', feel='dance', feelB='pop',
      prog={'A': '1 5 6 4', 'B': '6 5 4 5', 'C': '4 5 1 1'},
      lead='brass', dbl='strings', lead2='strings', comp='strings:stab', pad='choir', bass='sub:eight', drum='cine', riser=True,
      lay={'drum': .45, 'dbl': .8}, endHit='boom'),

    # ---------------- piano ----------------
    T('pn_letter', 'piano', '写给你的信', 'A Letter to You', 'Surat Untukmu', ['tender', 'romantic'], ['emo', 'family', 'wedding'],
      bpm=72, key='C', sc='maj', form='ABAC', arc='build', feel='ballad', ph=8,
      prog={'A': '1 5 6 3 4 1 4 5', 'B': '6 3 4 1 2 5 1 1', 'C': '4 5 3 6 2 5 1 1'},
      lead='piano', lead2='strings', comp='piano:ballad', pad='warmpad', bass='none',
      lay={'pad': .7, 'lead2': .75}, rev=2.6),
    T('pn_rain', 'piano', '窗边的雨', 'Rain by the Window', 'Hujan di Jendela', ['nostalgic', 'calm'], ['emo', 'daily', 'family'],
      bpm=126, ts=3, key='E', sc='min', form='ABAB', arc='wave', feel='waltz',
      prog={'A': '1 6 4 5', 'B': '4 5 1 6', 'C': '6 7 3 3'},
      lead='piano', leadC='celesta', lead2='strings', comp='piano:waltz', compAlt='arpUp', bass='none', pad='warmpad',
      lay={'pad': .6, 'lead2': .9}, rev=2.4, harm=False),
    T('pn_home', 'piano', '回家的路', 'The Way Home', 'Jalan Pulang', ['cozy', 'nostalgic'], ['family', 'emo', 'daily'],
      bpm=80, key='F', sc='maj', form='AABC', arc='build', feel='lilt',
      prog={'A': '1 3 4 1', 'B': '6 5 4 5', 'C': '4 5 6 1'},
      lead='piano', lead2='strings', comp='piano:alberti', bass='softbass:half', pad='warmpad',
      lay={'bass': .55, 'pad': .75}),
    T('pn_bloom', 'piano', '花开那天', 'The Day It Bloomed', 'Hari Bunga Mekar', ['hopeful', 'tender'], ['family', 'wedding', 'happy', 'beauty'],
      bpm=92, key='D', sc='maj', form='ABAC', arc='build', feel='pop',
      prog={'A': '1 5 6 4', 'B': '2 5 1 6', 'C': '4 1 5 5'},
      lead='piano', dbl='celesta', lead2='strings', comp='piano:arpUp', bass='softbass:half', drum='gentle',
      lay={'drum': .7, 'dbl': .8}),
    T('pn_stars', 'piano', '星光独白', 'Starlight Monologue', 'Monolog Bintang', ['dreamy', 'calm'], ['emo', 'scenery', 'doc'],
      bpm=62, key='Ab', sc='lyd', form='ABAC', arc='calm', feel='slow',
      prog={'A': '1 2 1 2', 'B': '6 2 4 5', 'C': '4 2 1 1'},
      lead='piano', lead2='strings', comp='epiano:arpUp', pad='pad', bass='softbass:pedal',
      lay={'lead2': .6}, rev=3.6, wet=.95),

    # ---------------- happy ----------------
    T('hp_sunny', 'happy', '晴天出发', 'Sunny Start', 'Mula Ceria', ['joyful', 'playful'], ['happy', 'travel', 'daily', 'pet', 'kids'],
      bpm=120, key='G', sc='maj', form='AABA', arc='build', feel='pop', feelB='dance',
      prog={'A': '1 5 6 4', 'B': '4 5 1 1', 'C': '6 4 5 5'},
      lead='marimba', leadB='flute', dbl='marimba', comp='uke:strum', bass='softbass:pop', drum='pop',
      lay={'drum': .4, 'dbl': .85, 'lead2': 2}, harm=False),
    T('hp_candy', 'happy', '跳跳糖', 'Popping Candy', 'Gula-Gula Letup', ['playful', 'energetic'], ['happy', 'event', 'product', 'party', 'reel'],
      bpm=128, key='C', sc='maj', form='ABAC', arc='build', feel='dance',
      prog={'A': '1 6 4 5', 'B': '4 5 3 6', 'C': '2 5 1 1'},
      lead='splk', lead2='bell', comp='epiano:stab', bass='synbass:synco', drum='four', arp='celesta:up16',
      lay={'drum': .4, 'arp': .8}),
    T('hp_picnic', 'happy', '野餐日', 'Picnic Day', 'Hari Berkelah', ['joyful', 'cozy'], ['happy', 'family', 'travel', 'foodie'],
      bpm=104, key='F', sc='maj', form='AABC', arc='wave', feel='lilt', sw=.66,
      prog={'A': '1 4 1 5', 'B': '6 2 5 1', 'C': '4 4 1 5'},
      lead='flute', leadC='piano', lead2='guitar', comp='guitar:strum', bass='softbass:folk', drum='folk', loct=1,
      lay={'drum': .4}, harm=False),
    T('hp_whistle', 'happy', '口哨小步', 'Whistle Walk', 'Langkah Bersiul', ['playful', 'cozy'], ['pet', 'happy', 'daily', 'kids'],
      bpm=112, key='D', sc='maj', form='ABAB', arc='build', feel='swing', sw=.64,
      prog={'A': '1 6 2 5', 'B': '4 1 2 5', 'C': '3 6 2 5'},
      lead='flute', loct=1, lead2='vibes', comp='pizz:block', bass='upright:walk', drum='gentle',
      lay={'drum': .35}),
    T('hp_party', 'happy', '派对时间', 'Party Time', 'Masa Parti', ['festive', 'energetic'], ['party', 'event', 'reel', 'happy'],
      bpm=124, key='A', sc='maj', form='AABC', arc='build', feel='dance',
      prog={'A': '1 4 6 5', 'B': '4 5 6 6', 'C': '4 5 1 1'},
      lead='brass', lead2='synth', comp='piano:stab', bass='softbass:eight', drum='breaks', riser=True,
      lay={'drum': .3}),

    # ---------------- luxury ----------------
    T('lx_velvet', 'lux', '丝绒夜色', 'Velvet Night', 'Malam Baldu', ['elegant', 'romantic'], ['product', 'fashion', 'beauty', 'wedding'],
      bpm=86, key='Db', sc='maj', form='ABAC', arc='wave', feel='ballad',
      prog={'A': '27 57 17 67', 'B': '47 37 67 57', 'C': '47 57 37 67', 'end': '17'},
      lead='piano', leadC='strings', lead2='strings', comp='epiano:pad', bass='softbass:half', drum='gentle',
      lay={'drum': .6}, rev=2.6),
    T('lx_gold', 'lux', '金色时刻', 'Golden Hour', 'Waktu Keemasan', ['elegant', 'hopeful'], ['product', 'scenery', 'wedding', 'home'],
      bpm=100, key='E', sc='maj', form='AABC', arc='build', feel='pop',
      prog={'A': '1 3 6 4', 'B': '4 5 6 1', 'C': '2 5 1 6'},
      lead='strings', leadB='piano', lead2='piano', comp='piano:arpUp', pad='pad', bass='sub:half', drum='pop',
      lay={'drum': .75}),
    T('lx_marble', 'lux', '大理石大厅', 'Marble Hall', 'Dewan Marmar', ['elegant', 'mysterious'], ['fashion', 'product', 'car', 'beauty'],
      bpm=92, key='A', sc='hmin', form='ABAC', arc='build', feel='pop', feelB='slow',
      prog={'A': '1 6 4 5', 'B': '6 3 4 5', 'C': '4 5 1 1'},
      lead='strings', leadB='piano', lead2='piano', comp='pizz:pulse', bass='sub:half', drum='half',
      lay={'drum': .5}),
    T('lx_silk', 'lux', '丝绸', 'Silk', 'Sutera', ['elegant', 'calm'], ['beauty', 'product', 'home', 'fashion'],
      bpm=76, key='F', sc='lyd', form='ABAB', arc='calm', feel='slow',
      prog={'A': '17 27 17 27', 'B': '37 27 67 57', 'end': '17'},
      lead='flute', lead2='epiano', comp='epiano:pad', bass='softbass:pedal', pad='warmpad',
      rev=2.8, harm=False),

    # ---------------- acoustic / folk ----------------
    T('fk_road', 'folk', '乡间小路', 'Country Road Morning', 'Jalan Desa', ['hopeful', 'cozy'], ['travel', 'scenery', 'family'],
      bpm=100, key='G', sc='maj', form='AABC', arc='build', feel='pop',
      prog={'A': '1 5 4 1', 'B': '6 4 1 5', 'C': '4 1 5 5'},
      lead='mando', leadB='flute', lead2='flute', comp='steel:strum', bass='softbass:folk', drum='folk',
      lay={'drum': .5}, harm=False),
    T('fk_campfire', 'folk', '营火', 'Campfire', 'Unggun Api', ['cozy', 'nostalgic'], ['family', 'travel', 'party', 'hobby'],
      bpm=138, ts=3, key='D', sc='maj', form='ABAB', arc='wave', feel='waltz',
      prog={'A': '1 1 4 1', 'B': '6 4 5 5', 'C': '4 5 1 1'},
      lead='flute', leadC='guitar', lead2='guitar', comp='guitar:strum', bass='softbass:folk', drum='waltz',
      lay={'drum': .5}, harm=False),
    T('fk_sunday', 'folk', '星期天', 'Lazy Sunday', 'Ahad Santai', ['calm', 'cozy'], ['daily', 'family', 'foodie', 'home'],
      bpm=92, key='C', sc='maj', form='ABAC', arc='calm', feel='lilt',
      prog={'A': '1 3 4 4', 'B': '6 5 4 4', 'C': '2 5 1 1'},
      lead='guitar', lead2='vibes', comp='guitar:pick', bass='upright:half', drum='gentle',
      lay={'drum': .5}),
    T('fk_wander', 'folk', '流浪笔记', "Wanderer's Notes", 'Catatan Pengembara', ['hopeful', 'nostalgic'], ['travel', 'scenery', 'doc'],
      bpm=108, key='E', sc='dor', form='AABC', arc='build', feel='pop',
      prog={'A': '1 4 1 4', 'B': '3 7 4 4', 'C': '6 7 1 1'},
      lead='flute', lead2='mando', comp='steel:strum', bass='softbass:folk', drum='folk', loct=1,
      lay={'drum': .45}),
    T('fk_uke', 'folk', '小四弦', 'Little Ukulele', 'Ukulele Kecil', ['joyful', 'playful'], ['happy', 'travel', 'pet', 'kids', 'beach'],
      bpm=116, key='F', sc='maj', form='ABAB', arc='build', feel='dance',
      prog={'A': '1 6 2 5', 'B': '4 5 1 1'},
      lead='kalimba', lead2='uke', comp='uke:strum', bass='upright:folk', drum='gentle',
      lay={'drum': .35}, harm=False),

    # ---------------- electronic ----------------
    T('el_neon', 'elec', '霓虹城市', 'Neon City', 'Kota Neon', ['cool', 'energetic'], ['reel', 'event', 'product', 'city', 'car'],
      bpm=122, key='F', sc='min', form='ABAC', arc='build', feel='dance',
      prog={'A': '1 6 3 7', 'B': '6 7 1 1', 'C': '4 6 7 7'},
      lead='synth', lead2='splk', pad='pad', arp='splk:up16', comp='none', bass='synbass:eight', drum='four', pump=True, riser=True,
      lay={'drum': .4, 'arp': .55}),
    T('el_lofi', 'elec', '慢拍日落', 'Chill Sunset', 'Senja Santai', ['calm', 'cool'], ['daily', 'foodie', 'hobby', 'travel'],
      bpm=82, key='Eb', sc='maj', form='ABAB', arc='calm', feel='swing', sw=.6,
      prog={'A': '47 37 27 17', 'B': '67 27 57 17', 'end': '17'},
      lead='epiano', lead2='vibes', comp='epiano:comp', bass='softbass:half', drum='lofi', tex=['vinyl'],
      lay={'drum': .3}, tight=False),
    T('el_pulse', 'elec', '心跳脉冲', 'Pulse', 'Denyut', ['energetic', 'cool'], ['fitness', 'reel', 'event', 'product'],
      bpm=128, key='A', sc='min', form='AABC', arc='build', feel='dance',
      prog={'A': '1 1 6 7', 'B': '4 6 7 7', 'C': '6 7 1 1'},
      lead='synth', lead2='splk', comp='splk:stab', pad='pad', bass='sub:synco', drum='four', pump=True, riser=True,
      lay={'drum': .35}),
    T('el_future', 'elec', '未来感', 'Future Glow', 'Cahaya Masa Depan', ['dreamy', 'inspiring'], ['product', 'reel', 'car', 'tech'],
      bpm=110, key='D', sc='lyd', form='ABAC', arc='build', feel='pop',
      prog={'A': '1 2 1 2', 'B': '6 2 4 5', 'C': '4 5 6 1'},
      lead='bell', leadB='synth', lead2='pad', arp='celesta:up16', pad='pad', comp='none', bass='sub:pedal', drum='breaks',
      lay={'drum': .6, 'arp': .4}, rev=3),
    T('el_tropic', 'elec', '热带假日', 'Tropical Holiday', 'Cuti Tropika', ['joyful', 'cool'], ['travel', 'beach', 'party', 'happy'],
      bpm=104, key='C', sc='maj', form='AABC', arc='build', feel='dance',
      prog={'A': '6 4 1 5', 'B': '4 5 6 6', 'C': '4 5 1 1'},
      lead='marimba', lead2='flute', comp='epiano:skank', bass='synbass:synco', drum='four', pump=True,
      lay={'drum': .4}),

    # ---------------- nature / ambient ----------------
    T('am_forest', 'amb', '森林晨光', 'Forest Morning', 'Pagi Hutan', ['calm', 'hopeful'], ['scenery', 'travel', 'nature', 'home'],
      bpm=70, key='G', sc='maj', form='ABAB', arc='calm', feel='slow', mel='penta', loct=1,
      prog={'A': '1 4 1 4', 'B': '6 4 1 5'},
      lead='flute', lead2='strings', arp='kalimba:kal', pad='warmpad', comp='none', bass='softbass:pedal', tex=['birds', 'wind'],
      lay={'arp': .45, 'bass': .55}, rev=3),
    T('am_ocean', 'amb', '海浪', 'Ocean Breath', 'Nafas Lautan', ['calm', 'dreamy'], ['scenery', 'beach', 'travel', 'beauty'],
      bpm=64, key='D', sc='maj', form='ABAB', arc='calm', feel='slow',
      prog={'A': '1 5 4 4', 'B': '6 5 4 1'},
      lead='bell', lead2='strings', comp='harp:harp', pad='pad', bass='sub:pedal', tex=['water'],
      lay={'lead2': .55}, rev=4, wet=1),
    T('am_mist', 'amb', '山间云雾', 'Mountain Mist', 'Kabus Gunung', ['mysterious', 'calm'], ['scenery', 'travel', 'doc', 'snow'],
      bpm=60, key='A', sc='dor', form='ABAB', arc='calm', feel='slow', mel='pmin',
      prog={'A': '1 4 1 7', 'B': '3 4 1 1'},
      lead='shaku', lead2='strings', comp='none', pad='pad', bass='sub:pedal', tex=['wind'],
      rev=4, wet=1),
    T('am_snow', 'amb', '初雪', 'First Snow', 'Salji Pertama', ['dreamy', 'tender'], ['snow', 'family', 'emo', 'scenery'],
      bpm=120, ts=3, key='E', sc='maj', form='ABAB', arc='calm', feel='waltz', loct=1,
      prog={'A': '1 4 1 5', 'B': '6 4 2 5'},
      lead='celesta', lead2='strings', comp='piano:arpUp', pad='warmpad', bass='none',
      rev=3.4),

    # ---------------- jazz / lounge (synthesised) ----------------
    T('jz_cafe', 'jazz', '转角咖啡', 'Corner Café', 'Kafe Simpang', ['cozy', 'elegant'], ['foodie', 'food', 'daily', 'home'],
      bpm=104, key='F', sc='maj', form='AABA', arc='wave', feel='swing', sw=.66,
      prog={'A': '27 57 17 67', 'B': '47 47 37 67', 'end': '17'},
      lead='vibes', lead2='epiano', comp='epiano:comp', bass='upright:walk', drum='brush',
      lay={'drum': .3}, harm=False),
    T('jz_bossa', 'jazz', '海边波萨', 'Seaside Bossa', 'Bossa Tepi Laut', ['romantic', 'calm'], ['beach', 'travel', 'foodie', 'wedding'],
      bpm=118, key='D', sc='maj', form='ABAB', arc='calm', feel='lilt',
      prog={'A': '17 27 37 27', 'B': '47 37 27 57', 'end': '17'},
      lead='flute', lead2='vibes', comp='guitar:comp', bass='upright:bossa', drum='bossa',
      lay={'drum': .3}, harm=False),
    T('jz_night', 'jazz', '夜灯', 'Late Night Lamp', 'Lampu Lewat Malam', ['romantic', 'calm'], ['emo', 'wedding', 'daily'],
      bpm=72, key='Bb', sc='maj', form='AABA', arc='calm', feel='swing', sw=.66,
      prog={'A': '17 67 27 57', 'B': '47 37 67 57', 'end': '17'},
      lead='piano', lead2='strings', comp='epiano:pad', bass='upright:walk', drum='brush',
      lay={'drum': .45}),

    # ---------------- documentary / inspirational ----------------
    T('dc_rise', 'doc', '向上', 'Rise Up', 'Bangkit', ['inspiring', 'hopeful'], ['doc', 'comm', 'product', 'fitness', 'home'],
      bpm=92, key='C', sc='maj', form='AABC', arc='build', feel='pop', feelB='slow',
      prog={'A': '1 5 6 4', 'B': '6 5 4 4', 'C': '4 5 6 1'},
      lead='piano', leadB='strings', lead2='strings', comp='piano:pulse', pad='pad', bass='sub:eight', drum='pop',
      lay={'drum': .7}, riser=True),
    T('dc_maker', 'doc', '匠心', 'The Maker', 'Si Pembuat', ['inspiring', 'mysterious'], ['doc', 'food', 'car', 'home', 'hobby'],
      bpm=88, key='D', sc='min', form='ABAC', arc='build', feel='pop',
      prog={'A': '1 7 6 7', 'B': '6 7 1 1', 'C': '4 5 1 1'},
      lead='piano', lead2='strings', comp='pizz:pulse', bass='sub:half', drum='half', pad='pad',
      lay={'drum': .55}),
    T('dc_earth', 'doc', '大地', 'Earth', 'Bumi', ['epic', 'calm'], ['doc', 'scenery', 'travel', 'nature'],
      bpm=76, key='E', sc='dor', form='ABAC', arc='build', feel='slow',
      prog={'A': '1 4 1 7', 'B': '6 7 1 4', 'C': '4 7 1 1'},
      lead='strings', leadB='flute', lead2='brass', comp='piano:pulse', pad='choir', bass='sub:pedal', drum='cine',
      lay={'drum': .8}, rev=3.2),
    T('dc_story', 'doc', '他们的故事', 'Their Story', 'Kisah Mereka', ['tender', 'inspiring'], ['comm', 'family', 'doc', 'emo'],
      bpm=84, key='G', sc='maj', form='ABAC', arc='build', feel='ballad',
      prog={'A': '1 3 6 4', 'B': '4 5 1 6', 'C': '2 5 1 1'},
      lead='piano', lead2='strings', comp='guitar:pick', bass='softbass:half', drum='gentle',
      lay={'drum': .6}),

    # ---------------- classical style (synthesised) ----------------
    T('cl_waltz', 'class', '春之圆舞', 'Spring Waltz', 'Waltz Musim Bunga', ['elegant', 'joyful'], ['wedding', 'party', 'family'],
      bpm=150, ts=3, key='D', sc='maj', form='AABA', arc='wave', feel='waltz', ph=8,
      prog={'A': '1 1 5 5 5 5 1 1', 'B': '4 4 1 1 2 5 1 1'},
      lead='strings', leadB='flute', lead2='flute', comp='pizz:waltz', bass='none', drum='none'),
    T('cl_baroque', 'class', '巴洛克早晨', 'Baroque Morning', 'Pagi Barok', ['elegant', 'playful'], ['foodie', 'home', 'comm'],
      bpm=100, key='G', sc='maj', form='ABAC', arc='wave', feel='pop', tight=True,
      prog={'A': '1 4 5 1', 'B': '6 2 5 1', 'C': '4 5 3 6'},
      lead='strings', leadC='harp', lead2='strings', comp='harp:alberti', bass='upright:walk', drum='none'),
    T('cl_hymn', 'class', '光之合唱', 'Choral Light', 'Cahaya Koir', ['tender', 'epic'], ['wedding', 'emo', 'doc'],
      bpm=64, key='F', sc='maj', form='ABAC', arc='build', feel='slow',
      prog={'A': '1 4 1 5', 'B': '6 4 1 5', 'C': '4 5 6 1'},
      lead='strings', lead2='strings', comp='strings:pad', pad='choir', bass='softbass:pedal', drum='none',
      lay={'pad': .5}, rev=3.6, wet=.9),

    # ---------------- food & lifestyle ----------------
    T('fd_kitchen', 'food', '厨房节奏', 'Kitchen Groove', 'Rentak Dapur', ['playful', 'cool'], ['food', 'foodie', 'reel', 'hobby'],
      bpm=100, key='E', sc='dor', form='ABAB', arc='build', feel='swing', sw=.6,
      prog={'A': '17 47 17 47', 'B': '37 47 57 57', 'end': '17'},
      lead='marimba', lead2='epiano', comp='epiano:comp', bass='softbass:synco', drum='breaks',
      lay={'drum': .3}, harm=False),
    T('fd_brunch', 'food', '早午餐', 'Sunday Brunch', 'Sarapan Lewat', ['cozy', 'joyful'], ['food', 'foodie', 'daily', 'family'],
      bpm=96, key='A', sc='maj', form='AABC', arc='wave', feel='lilt',
      prog={'A': '1 3 4 5', 'B': '2 5 1 6', 'C': '4 4 1 1'},
      lead='vibes', lead2='flute', comp='guitar:pick', bass='upright:half', drum='gentle',
      lay={'drum': .35}),
    T('fd_market', 'food', '夜市', 'Night Market', 'Pasar Malam', ['energetic', 'festive'], ['food', 'foodie', 'travel', 'event'],
      bpm=114, key='D', sc='mix', form='ABAC', arc='build', feel='dance',
      prog={'A': '1 7 4 1', 'B': '4 4 7 1', 'C': '5 4 1 1'},
      lead='synth', lead2='marimba', comp='pizz:stab', bass='synbass:pop', drum='pop',
      lay={'drum': .35}),

    # ---------------- traditional / cultural (synthesised) ----------------
    T('tr_lantern', 'trad', '红灯笼', 'Red Lanterns', 'Tanglung Merah', ['festive', 'joyful'], ['family', 'party', 'event', 'cny'],
      bpm=112, key='G', sc='maj', form='AABC', arc='build', feel='pop', mel='penta', loct=1,
      prog={'A': '1 6 5 1', 'B': '4 5 6 5', 'C': '4 5 1 1'},
      lead='dizi', lead2='koto', comp='koto:harp', bass='softbass:half', drum='world', kitAccent='gong',
      lay={'drum': .4}, harm=False),
    T('tr_river', 'trad', '江南水乡', 'Water Town', 'Pekan Air', ['tender', 'nostalgic'], ['travel', 'scenery', 'family', 'emo'],
      bpm=72, key='D', sc='maj', form='ABAC', arc='wave', feel='ballad', mel='penta',
      prog={'A': '1 6 2 5', 'B': '6 3 4 1', 'C': '2 6 5 1'},
      lead='erhu', leadC='dizi', lead2='koto', comp='koto:arpUp', pad='warmpad', bass='softbass:pedal', drum='none',
      harm=False, rev=2.8),
    T('tr_sakura', 'trad', '樱花小径', 'Sakura Path', 'Laluan Sakura', ['calm', 'nostalgic'], ['travel', 'scenery', 'japan'],
      bpm=76, key='A', sc='phr', form='ABAB', arc='calm', feel='slow', mel='miyako',
      prog={'A': '1 6 2 1', 'B': '4 2 1 1'},
      lead='shaku', lead2='koto', comp='koto:harp', pad='pad', bass='sub:pedal', drum='none',
      harm=False, rev=3),
    T('tr_drums', 'trad', '节庆鼓声', 'Festival Drums', 'Gendang Perayaan', ['festive', 'energetic'], ['event', 'party', 'comm', 'cny'],
      bpm=126, key='C', sc='maj', form='ABAC', arc='build', feel='dance', mel='penta', loct=1,
      prog={'A': '1 1 5 1', 'B': '6 5 1 1', 'C': '4 5 1 1'},
      lead='dizi', lead2='koto', comp='koto:stab', bass='softbass:eight', drum='world', kitAccent='gong',
      lay={'drum': .3}, harm=False, endHit='gong'),
    T('tr_kampung', 'trad', '甘榜黄昏', 'Kampung Dusk', 'Senja di Kampung', ['calm', 'nostalgic'], ['family', 'travel', 'comm', 'scenery'],
      bpm=88, key='F', sc='maj', form='ABAB', arc='wave', feel='lilt', mel='penta',
      prog={'A': '1 1 5 1', 'B': '4 4 5 1'},
      lead='bell', lead2='marimba', comp='marimba:bell8', bass='softbass:pedal', drum='world',
      lay={'drum': .5}, harm=False, rev=2.4),
]


def tempo(bpm, ts):
    eff = bpm if ts == 4 else bpm / 1.5
    return 'slow' if eff < 80 else 'mid' if eff < 110 else 'fast'


def main():
    ids = set()
    for t in TRACKS:
        assert t['id'] not in ids, t['id']; ids.add(t['id'])
        assert t['cat'] in [c[0] for c in CATS], t['id']
        for m in t['mood']: assert m in MOODS, (t['id'], m)
        t['tempo'] = tempo(t['bpm'], t.get('ts', 4))
        t['seed'] = sum(ord(c) * (i + 1) for i, c in enumerate(t['id'])) * 7919 % 2147483647
    lib = {
        'version': 1,
        'note': 'All tracks are original music composed by the app (music/engine.js). See dev/music/build_library.py.',
        'cats': [{'id': c[0], 'icon': c[1], 'n': [c[2], c[3], c[4]], 'd': c[5]} for c in CATS],
        'moods': MOODS, 'tempi': TEMPI, 'licences': LIC, 'tracks': TRACKS,
    }
    out = ROOT / 'music' / 'library.json'
    out.write_text(json.dumps(lib, ensure_ascii=False, indent=1), encoding='utf-8')
    from collections import Counter
    print(len(TRACKS), 'tracks', dict(Counter(t['cat'] for t in TRACKS)))


if __name__ == '__main__':
    main()
