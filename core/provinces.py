# Official province names and their capitals, in alphabetical order.
PROVINCE_CAPITALS = {
    'آذربایجان شرقی': 'تبریز',
    'آذربایجان غربی': 'ارومیه',
    'اردبیل': 'اردبیل',
    'اصفهان': 'اصفهان',
    'البرز': 'کرج',
    'ایلام': 'ایلام',
    'بوشهر': 'بوشهر',
    'تهران': 'تهران',
    'چهارمحال و بختیاری': 'شهرکرد',
    'خراسان جنوبی': 'بیرجند',
    'خراسان رضوی': 'مشهد',
    'خراسان شمالی': 'بجنورد',
    'خوزستان': 'اهواز',
    'زنجان': 'زنجان',
    'سمنان': 'سمنان',
    'سیستان و بلوچستان': 'زاهدان',
    'فارس': 'شیراز',
    'قزوین': 'قزوین',
    'قم': 'قم',
    'کردستان': 'سنندج',
    'کرمان': 'کرمان',
    'کرمانشاه': 'کرمانشاه',
    'کهگیلویه و بویراحمد': 'یاسوج',
    'گلستان': 'گرگان',
    'گیلان': 'رشت',
    'لرستان': 'خرم\u200cآباد',
    'مازندران': 'ساری',
    'مرکزی': 'اراک',
    'هرمزگان': 'بندرعباس',
    'همدان': 'همدان',
    'یزد': 'یزد',
}

PROVINCE_CHOICES = tuple((province, province) for province in PROVINCE_CAPITALS)
CITY_PROVINCES = {capital: province for province, capital in PROVINCE_CAPITALS.items()}
CITY_PROVINCES.update({province: province for province in PROVINCE_CAPITALS})
CITY_PROVINCES['خرم آباد'] = 'لرستان'
