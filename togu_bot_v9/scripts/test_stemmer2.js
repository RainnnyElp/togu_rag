const stopwords = new Set(["какие", "когда", "сколько", "почему", "зачем", "чтобы", "после", "вместе"]);
const query = "какие есть направления с бюджетными местами по информатике?";
const keywords = query
    .replace(/[^\wа-яА-ЯёЁ\s]/gi, '')
    .split(/\s+/)
    .filter(w => w.length > 4 && !stopwords.has(w.toLowerCase()))
    .map(w => {
       return w.toLowerCase().replace(/(ыми|ими|ами|ями|ого|его|ому|ему|ых|их|ую|юю|ая|яя|ое|ее|ой|ей|ий|ый|ем|им|ом|ам|ям|ев|ов|ия|ии|ию|ие|ья|ье|ью|и|ы|а|у|о|е|й|ь)+$/g, '');
    })
    .filter(w => w.length >= 4);

console.log("Stems:", keywords);
