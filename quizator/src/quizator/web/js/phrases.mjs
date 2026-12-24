const ALTERNATIVES = /\[([^[\]]*)\]/;

// "[Bien vu|Exact], lieutenant." : un crochet propose des alternatives, éventuellement imbriquées.
// "{answers}" est remplacé après le tirage, donc une valeur n'est jamais interprétée comme gabarit.
export function expandPhrase(template, values = {}, random = Math.random) {
  let text = template;
  let match = ALTERNATIVES.exec(text);
  while (match) {
    const options = match[1].split("|");
    const option = options[Math.floor(random() * options.length)];
    text = text.slice(0, match.index) + option + text.slice(match.index + match[0].length);
    match = ALTERNATIVES.exec(text);
  }
  return text.replace(/\{(\w+)\}/g, (placeholder, name) => (Object.hasOwn(values, name) ? String(values[name]) : placeholder));
}

export function phraseGenerator(templates, random = Math.random) {
  let previous = null;
  return (values = {}) => {
    let phrase;
    for (let attempt = 0; attempt < 5; attempt += 1) {
      phrase = expandPhrase(templates[Math.floor(random() * templates.length)], values, random);
      if (phrase !== previous) break;
    }
    previous = phrase;
    return phrase;
  };
}
