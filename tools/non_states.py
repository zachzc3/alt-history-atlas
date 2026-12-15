"""Entries in historical-basemaps that are not states: ways of life ("Plain bison hunters"), archaeological cultures
("Hopewell Culture"), and peoples without a state of their own ("Slavonic tribes", "Khoisan"). The atlas leaves their
land blank, so only states and civilizations are painted.

    python tools/non_states.py data/history/atlas.json     # clear them in a built file
build_history.py calls clear() before it writes.
"""
import json, re, sys

PATTERN = re.compile(r'hunter|gatherer|forager|foraging|herders|cereal farmers|\bcultures?\b|\bcomplex\b|\btribes\b|\bpeoples\b|'
                     r'^Inuit$|^Papuans$|^Polynesians$|^Khoisan$|aborigin', re.I)

NAMES = {
    # Europe and northern Eurasia
    'Prussians', 'Curonians', 'Ests', 'Finns', 'Karelians', 'Veps', 'Permians', 'Mordvinians', 'Bashkirs', 'Saami', 'Sámi',
    'Siberians', 'Tungus', 'Chukchi', 'Koryaks', 'Nenets', 'Kurykans', 'Karakalpaks', 'Alans', 'Ainu', 'Ainus',
    # Africa
    'Bantu peoples', 'Nguni', 'Shona', 'Malagasy', 'Ovimbundu', 'Oromo', 'Touareg', 'Arabs', 'Guanches',
    # Australia and the Pacific
    'Maori', 'Maoris', 'Māori', 'M?ori', 'Wiradjuri', 'Yuin', 'Ngambri',
    # North America: peoples and their homelands, archaeological cultures
    'Abnaki', 'Anishinabewaki ᐊᓂᔑᓈᐯᐗᑭ', 'Apache', 'Assiniboin', 'Athabascan', 'Athabaskan', 'Caddo', 'Calusa', 'Catawba',
    'Cherokee', 'ᏣᎳᎫᏪᏘᏱ Tsalaguwetiyi (Cherokee, East)', 'Cheyenne', 'Chickasaw', 'Chahta Yakni (Choctaw)', 'Choctaw',
    'Chiricahua Apache', 'Comanche', 'Nʉmʉnʉʉ (Comanche)', 'Conoy', 'Cree', 'Crow', 'Cusabo', 'Delaware',
    'Lənape Haki-nk (Lenni-Lenape)', 'Dënéndeh', 'Erie', 'Garífuna', 'Ho-de-no-sau-nee-ga (Haudenosaunee)', 'Iroquois',
    'Hopi', 'Illinois', 'Innu', 'Montagnais Innu', 'Naskapi Innu', 'Nitassinan (Innu)', 'Inupiaq', 'Iowa', 'Kaskaskia',
    'Kiowa', 'Lumbee', 'Mahican', 'Manahoac', 'Mescalero', 'Miami', "Mi'kma'ki", 'Michif Piyii (Métis)', 'Muskogee',
    'Mvskoke (Muscogee / Creek)', 'Narragansett', 'Natchez', 'Navaho', 'Navajo', 'Nentego (Nanticoke)',
    'Newe (Western Shoshone)', 'Nipmuc', 'Northern Paiute', 'Nunavik', 'Núu-agha-tʉvʉ-pʉ̱ (Ute)', 'Ute', "O'odham Jeweḍ",
    'O-ga-xpa Ma-zhoⁿ (O-ga-xpa)', 'Osage', '𐓏𐒰𐓓𐒰𐓓𐒷  𐒼𐓂𐓊𐒻  𐓆𐒻𐒿𐒷  𐓀𐒰^𐓓𐒰^(Osage)', 'Očhéthi Šakówiŋ',
    'Pawnee', 'Pennacook', 'Piscataway', 'Pocumtuk', 'Pomo', 'Potawatomi', 'Quapaw', 'Sahtu', 'Santee', 'Seminole',
    'Shawandasse Tula (Shawanwaki/Shawnee)', 'Shawnee', 'Shoshone-Bannock', 'Shoshoni', 'S’atsoyaha (Yuchi)',
    'Susquehanna', 'Susquehannock', "T'atsaot'ine", 'Teton', 'Tlinoit', 'Tutelo', 'Wappinger', 'Wappynger', 'Yakama',
    'Confederated Tribes of Siletz Indians', 'Wabanaki (Dawnland Confederacy)', 'Dorset', 'Thule', 'Anasazi', 'Mogollon',
    'Pueblos', 'Coahuiltec', 'Coahuiltecan', 'Cochimí', 'Cahitas', 'Guachichil', 'Guachichiles', 'Guachimis',
    'Guamar / Pecchichitane', 'Guamares', 'Tepehuán', 'Zacateco', 'Zacatecs', 'Tamalipueca', 'Tahues', 'Nayarit',
    'Hñähñu (Otomí)', 'Wixárika (Huichol)',
    # Caribbean, Central and South America: peoples, not the states and civilizations of the region
    'Taino', 'Arawaks', 'Ciboney', 'Macorix', 'Guanahatabeyes', 'Kalinago (Island Carib)', 'Yamayeka (Yamaye)',
    'Maya Yucateco', "Ch'orti'", 'Achí', 'Poqomam', "Q'anjob'al", "Q'eqchi'", 'Winaq Qo’ (Mam)', 'Winik Atel (Tzeltal)',
    "Winikon bä lojon/Xk’ukwits/Ajlumob/Otulob (Ch'ol)", 'Xinca', 'Lenca', 'Pech', 'Tolupan', 'Mayangna', 'Rama',
    'Matagalpa/Cacaopera', 'Chorotega', 'Huetar', 'Bribri', 'Tjer-di/Teribe Broram', 'Buglé and Ngäbé', 'Guna Yala',
    'Emberá', 'Emberá Dobidá', 'Emberá/Eperara/Épera', 'Zenú', 'Mokaná', 'Wayúu', 'Kogui/Kaggabba', 'Guane', 'Pijao',
    'Nasa', 'Pasto', 'Ãwa', 'Tsa\'chila', 'Timotes', 'Cuica', 'Barí', 'Achagua', 'Guahibo/Hiwi', 'Amorúa',
    'Yaruro/Pumé', 'Warao', 'Kalina/Kariña', 'Lokono (Arawak)', 'Akawaio/Akawayo', 'Patamona/Ingarikó', 'Pemón',
    'Wapishana/Wapixana', 'Trio/Wü tarëno', 'Yanomami', 'Walimanai (Baniwa)', 'Nükak Makü',
    'Muina Murui / Murui-Muinanɨ', "A'i Cofán/Kofán", 'Kichwa', 'Kichwa (Amazónico)', 'Kichwa Lamista', 'Shuar',
    'Shuar-Wampis', 'Awajún', 'Kañari', 'Paltas', 'Manteño-Huancavilca', 'Ashaninka', 'Yanesha', 'Yine', 'Yaminawá',
    'Esse ejja', 'Sirionó', 'Quechua', 'Aymara', 'Uru', 'Kolla', 'Chichas', 'Diaguita', 'Huarpe', 'Tonokoté', 'Qom',
    'Moqoit', 'Mbya', 'Tekohá (Guarani)', 'Tupis', 'Puri', 'Charrúa', 'Mapuche', 'Wallmapu (Mapuche)',
    'Aónikenk (Tehuelche)', 'Günün a atük (Günün a küna)', "Selk'nam", 'Henîa-Kamiare', 'Paramas',
    # Aboriginal peoples of Australia
    'Agwarmin', 'Amangu', 'Anggamudi', 'Arabana', 'Arrernte', 'Awabakal', 'Awngthim', 'Badimaya', 'Ballardong',
    'Banggarla', 'Baraba Baraba', 'Barindji', 'Barkindji', 'Barundji', 'Barunggam', 'Bibbulman', 'Bidjara',
    'Bigambul', 'Biri', 'Biripi', 'Birria', 'Boonwurrung', 'Buandig', 'Bundjalung', 'Dainggatti', 'Darkinung',
    'Darumbal', 'Dharawala', 'Dharug', 'Dja Dja Wurrung', 'Djabwurung', 'Djargurdwurung', 'Djirbalngan',
    'Dyungungoo (Gubbi Gubbi)', 'Eora', 'Ganggalida', 'Gangulu', 'Gayiri', 'Geawegal', 'Goreng', 'Gugu-Badhun',
    'Gulidjan', 'Gumbainggir', 'Gunditjmara', 'Gundungurra', 'Gunggari', 'Gureng Gureng', 'Guringai',
    'Guugu-Yimidhirr', 'Iningai', 'Jaitmatang', 'Jardwadjali', 'Kalaako/Malpa', 'Kalaamaya', 'Kalkadoon', 'Kamilaroi',
    'Kaniyang', 'Kariyarra', 'Kaurna Pangkarra', 'Kokatha', 'Kooma', 'Kuku-yalanji', 'Kungarakany', 'Kunja', 'Kunjen',
    'Kurnai', 'Kuwarra', 'Larrakia', 'Luthigh', 'Madi Madi', 'Maiawali', 'Mandjindja', 'Maya', 'Mbara', 'Meru',
    'Minang', 'Mirning', 'Muruwari', 'Narangga', 'Nawu', 'Ngadjuri', 'Nganyaywana', 'Ngarabal', 'Ngargad', 'Ngarigo',
    'Ngarinyin', 'Ngarluma', 'Ngarrindjeri', 'Ngatatjara', 'Nguburinji', 'Ngunawal', 'Ngurraiillam', 'Nhanta',
    'Nukunu', 'Nyaki-nyaki', 'Nyanganyatjara', 'Nyangumarda', 'Nyawaygi', 'Peramangk', 'Pinjarup', 'Pitta-Pitta',
    'Taungurung', 'Thaayorre', 'Thalanyji', 'Tharawal', 'Uutaalnganu', 'Wadjigu', 'Wailwan', 'Wajuk', 'Waka Waka',
    'Wakabunga', 'Walangama', 'Wangkumara', 'Wardandi', 'Warlpiri', 'Wathaurong', 'Watjarri', 'Waveroo', 'Wawula',
    'Wergaia', 'Wiilman', 'Wik', 'Wiljali', 'Wirangu', 'Wongaibon', 'Wonnarua', 'Worimi', 'Wudjari', 'Wulgurukaba',
    'Wunumara', 'Wurundjeri', 'Yankuntjatjara', 'Yidinjdji', 'Yirandali', 'Yolngu', 'Yorta Yorta', 'Yuat', 'Yugambeh',
    'Yuggera',
}


def is_non_state(name):
    return bool(name) and (name in NAMES or bool(PATTERN.search(name)))


def clear(atlas):
    """Blank the land of every non-state, keeping the nation list (and so every state's number) as it is."""
    gone = {i + 1 for i, n in enumerate(atlas['nations']) if is_non_state(n['name'])}
    for s in atlas['snapshots']:
        s['owners'] = [0 if o in gone else o for o in s['owners']]
        for arr in (s.get('detail') or {}).values():
            for k in range(1, len(arr), 2):
                if arr[k] in gone:
                    arr[k] = 0
        for key in ('parents', 'flags'):
            if s.get(key):
                s[key] = {k: v for k, v in s[key].items() if int(k) not in gone}
    return gone


if __name__ == '__main__':
    path = sys.argv[1]
    with open(path, encoding='utf-8') as fh:
        a = json.load(fh)
    gone = clear(a)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(a, fh, ensure_ascii=False, separators=(',', ':'))
    print(len(gone), 'non-states cleared')
