const stopwords = new Set(["какие", "когда", "сколько", "почему", "зачем", "чтобы", "после", "вместе"]);
const query = "какие есть направления с бюджетными местами по информатике?";
const keywords = query
    .replace(/[^\wа-яА-ЯёЁ\s]/gi, '')
    .split(/\s+/)
    .filter(w => w.length > 4 && !stopwords.has(w.toLowerCase()))
    .map(w => {
       const word = w.toLowerCase();
       return word.replace(/(ые|ых|ым|ми|ом|ам|ем|ой|ие|их|им|ий|ая|ую|яя|юю|ое|ее|ов|ев|ей|ия|ии|ию|ья|ье|ью|и|ы|а|у|о|е|й|ь)$/g, '');
    })
    .filter(w => w.length >= 4);

console.log("Stems:", keywords);
