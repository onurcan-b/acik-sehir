(() => {
  const format = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 1 });
  const month = new Intl.DateTimeFormat('tr-TR', { month: 'long', year: 'numeric', timeZone: 'UTC' });
  const day = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeZone: 'UTC' });
  const fuels = [
    ['coal', 'Kömür', '#81675c'], ['gas', 'Doğal gaz', '#ba7950'], ['hydro', 'Hidroelektrik', '#4389b2'],
    ['wind', 'Rüzgâr', '#2c9b7a'], ['solar', 'Güneş', '#d2a13e'], ['bioenergy', 'Biyoenerji', '#6c9d57'],
    ['otherRenewables', 'Diğer yenilenebilir', '#80a89a'], ['otherFossil', 'Diğer fosil', '#81798e'],
  ];

  function node(tag, label, className) {
    const element = document.createElement(tag);
    if (label) element.textContent = label;
    if (className) element.className = className;
    return element;
  }

  function value(amount, unit) {
    return Number.isFinite(amount) ? format.format(amount) + ' ' + unit : '—';
  }

  function card(label, amount, unit, period) {
    const element = node('article', null, 'card');
    element.append(node('h3', label), node('strong', value(amount, unit)), node('small', period));
    return element;
  }

  function chart(title, rows, key, unit, dateFormat) {
    const figure = node('figure', null, 'national-chart');
    figure.append(node('figcaption', title));
    const points = rows.slice(-12).filter(row => Number.isFinite(row[key]));
    const max = Math.max(1, ...points.map(row => row[key]));
    const list = node('ol', null, 'national-bars');
    for (const row of points) {
      const period = dateFormat.format(new Date(row.period));
      const label = period + ' · ' + value(row[key], unit);
      const item = node('li');
      item.title = label;
      item.append(node('span', label, 'national-sr'));
      const bar = node('i');
      bar.style.height = (100 * row[key] / max) + '%';
      item.append(bar);
      list.append(item);
    }
    figure.append(list);
    if (points.length) {
      const axis = node('div', null, 'national-axis');
      axis.append(node('small', dateFormat.format(new Date(points[0].period))),
        node('small', dateFormat.format(new Date(points.at(-1).period))));
      figure.append(axis);
    }
    return figure;
  }

  function mix(row) {
    const figure = node('figure', null, 'national-chart');
    figure.append(node('figcaption', 'Elektrik üretim karması'));
    const list = node('ul', null, 'national-mix');
    for (const [key, label, color] of fuels) {
      if (!Number.isFinite(row[key])) continue;
      const item = node('li');
      const line = node('div', null, 'national-axis');
      line.append(node('span', label), node('small', value(row[key], 'TWh')));
      const track = node('div', null, 'bar');
      const bar = node('i');
      bar.style.width = Math.min(100, 100 * row[key] / row.generation) + '%';
      bar.style.backgroundColor = color;
      track.append(bar);
      item.append(line, track);
      list.append(item);
    }
    figure.append(list);
    return figure;
  }

  function demand(row, period) {
    const detail = Number.isFinite(row.demandYoY)
      ? period + ' · yıllık ' + value(row.demandYoY, '%') : period;
    return card('Elektrik talebi', row.demand, 'TWh', detail);
  }

  function render(data) {
    const economy = document.getElementById('national-economy');
    const energy = document.getElementById('national-energy');
    const electricity = data.electricity || {};
    const cards = data.cards || {};
    const energyRows = electricity.rows || [];
    const energyLatest = energyRows.at(-1);
    const cardsLatest = cards.rows?.at(-1);
    economy.replaceChildren();
    energy.replaceChildren();
    const economyCards = node('div', null, 'cards');
    const period = energyLatest ? month.format(new Date(energyLatest.period)) : '';
    if (energyLatest) economyCards.append(demand(energyLatest, period));
    if (cardsLatest) {
      const current = new Date(cardsLatest.period);
      const compare = offset => {
        const period = new Date(current.getTime() - offset * 86400000).toISOString().slice(0, 10);
        const previous = cards.rows.find(row => row.period === period);
        return previous?.spending > 0 ? 100 * (cardsLatest.spending / previous.spending - 1) : null;
      };
      const spending = card('Kart harcamaları', cardsLatest.spending, 'milyar TL',
        day.format(current) + ' · haftalık, nominal');
      const changes = ['Haftalık ' + value(compare(7), '%'), 'Yıllık ' + value(compare(364), '%')];
      spending.append(node('small', changes.join(' · ')));
      economyCards.append(spending);
    } else {
      economyCards.append(card('Kart harcamaları', null, '', 'İlk haftalık veri bekleniyor'));
    }
    economy.append(economyCards);
    if (cardsLatest) {
      economy.append(chart('Haftalık kart harcamaları · milyar TL', cards.rows, 'spending', 'milyar TL', day));
      if (cards.provider === 'finansmeydani') {
        const credit = node('p', 'TCMB EVDS verisini derleyen ', 'national-source');
        const link = node('a', 'Finans Meydanı');
        link.href = 'https://finansmeydani.com/veri/kart-harcamalari';
        credit.append(link, ' · CC BY 4.0');
        economy.append(credit);
      }
    }
    if (cards.status === 'unavailable') economy.append(node('p', 'TCMB erişimi kesintili. Son başarılı yayın gösteriliyor.'));
    if (!energyLatest) {
      energy.append(node('p', 'İlk elektrik verisi bekleniyor.'));
      return;
    }
    const indicators = node('div', null, 'cards');
    indicators.append(demand(energyLatest, period), card('Elektrik üretimi', energyLatest.generation, 'TWh', period),
      card('Yenilenebilir payı', energyLatest.renewables, '%', period),
      card('Karbon yoğunluğu', energyLatest.intensity, 'gCO₂e/kWh', period));
    energy.append(indicators);
    const charts = node('div', null, 'national-charts');
    charts.append(chart('Aylık elektrik talebi · TWh', energyRows, 'demand', 'TWh', month), mix(energyLatest));
    energy.append(charts);
    if (electricity.status === 'unavailable') energy.append(node('p', 'Ember erişimi kesintili. Son başarılı yayın gösteriliyor.'));
  }

  fetch('data/national.json').then(response => {
    if (!response.ok) throw new Error('National indicators unavailable');
    return response.json();
  }).then(render).catch(() => render({}));
})();
