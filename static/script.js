// Makes the page work. It talks only to our own server, so API keys never reach the browser.

// Short way to find an element by its id
const $ = (id) => document.getElementById(id);

let result = null; // the latest research, used by the download button

// Change the text under every worker card
function setCards(text) {
    document.querySelectorAll('[data-agent]').forEach((card) => {
        card.classList.remove('done');
        card.querySelector('span').textContent = text;
    });
}

// 1. When the page opens: is the server running, and in which mode?
async function checkServer() {
    try {
        const response = await fetch('/health');
        if (!response.ok) throw new Error('Server unavailable');
        const data = await response.json();

        $('mode').textContent = data.demo
            ? 'Demo mode: made-up data, no paid requests.'
            : 'Live mode: treg and OpenAI charges may apply.';
        $('submit').disabled = false;
    } catch (error) {
        $('mode').textContent = 'Server unavailable. Start it, then reload this page.';
    }
}

// Add an element with text. Words inside **stars** become bold.
function addText(parent, tag, text) {
    const element = document.createElement(tag);
    text.split(/\*\*(.+?)\*\*/).forEach((part, index) => {
        if (index % 2 === 1) {
            const bold = document.createElement('strong');
            bold.textContent = part;
            element.append(bold);
        } else {
            element.append(part);
        }
    });
    parent.append(element);
    return element;
}

// Turn the report's # and - symbols into real headings and bullet lists
function showText(target, text) {
    target.replaceChildren();
    let list = null;

    for (const rawLine of text.split('\n')) {
        const line = rawLine.trim();
        const heading = line.match(/^#{1,6}\s+(.*)/);
        const bullet = line.match(/^(?:[-*]|\d+\.)\s+(.*)/);

        if (bullet) {
            if (!list) {
                list = document.createElement('ul');
                target.append(list);
            }
            addText(list, 'li', bullet[1]);
            continue;
        }

        list = null;
        if (heading) addText(target, 'h3', heading[1]);
        else if (line && line !== '---') addText(target, 'p', line);
    }
}

// A link, used for email addresses and profiles
function makeLink(address, text) {
    const link = document.createElement('a');
    link.href = address;
    link.textContent = text;
    return link;
}

// The table of people and emails
function showContacts(contacts) {
    $('contacts').replaceChildren();
    if (!contacts.length) {
        addText($('contacts'), 'p', 'No people found.');
        return;
    }

    const table = document.createElement('table');
    const header = table.insertRow();
    for (const name of ['Name', 'Job title', 'Email', 'Email status', 'Profile']) {
        addText(header, 'th', name);
    }

    for (const person of contacts) {
        const row = table.insertRow();
        row.insertCell().textContent = person.name;
        row.insertCell().textContent = person.title;

        const emailCell = row.insertCell();
        if (person.email) emailCell.append(makeLink(`mailto:${person.email}`, person.email));
        else emailCell.textContent = '—';

        row.insertCell().textContent = person.email_status;

        const profileCell = row.insertCell();
        if (person.profile_url.startsWith('https://')) {
            profileCell.append(makeLink(person.profile_url, 'LinkedIn'));
        } else {
            profileCell.textContent = '—';
        }
    }
    $('contacts').append(table);
}

// 2. Show the research on the page
function showResult(data) {
    result = data;
    $('result-title').textContent = data.company;
    $('cost').textContent =
        `Recorded treg cost: $${Number(data.treg_cost_usd).toFixed(6)} · ${data.status}`;
    $('date').textContent = `Researched on ${data.date}`;
    showText($('report'), data.report);
    showText($('pitch'), data.pitch);
    $('pitch-panel').hidden = !data.pitch; // only when a product was entered
    showContacts(data.contacts);

    // Warnings
    $('warnings').replaceChildren();
    for (const warning of data.warnings) {
        const line = document.createElement('p');
        line.className = 'warning';
        line.textContent = warning;
        $('warnings').append(line);
    }

    // Evidence: one box per item that opens on click
    $('evidence').replaceChildren();
    for (const row of data.evidence) {
        const box = document.createElement('details');
        const title = document.createElement('summary');
        const content = document.createElement('pre');
        title.textContent = `[${row.id}] ${row.source}`;
        content.textContent = JSON.stringify(row.data, null, 2);
        box.append(title, content);
        $('evidence').append(box);
    }

    // Call log
    $('calls').textContent = JSON.stringify(data.calls, null, 2);

    // Mark the finished workers
    document.querySelectorAll('[data-agent]').forEach((card) => {
        const done = data.completed.includes(card.dataset.agent);
        card.classList.toggle('done', done);
        card.querySelector('span').textContent = done ? 'Stage finished' : 'Not completed';
    });

    $('results').hidden = false;
}

// 3. When the user clicks "Research company"
$('research-form').addEventListener('submit', async (event) => {
    event.preventDefault(); // do not reload the page

    $('submit').disabled = true; // prevents double clicks (and double charges)
    $('results').hidden = true;
    result = null;
    $('status').className = '';
    $('status').textContent = 'Research in progress… please wait.';
    setCards('Queued / running');

    try {
        const response = await fetch('/research', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                company_name: $('company').value.trim(),
                product: $('product').value.trim(),
            }),
        });
        const data = await response.json();

        if (!response.ok) {
            const message = typeof data.detail === 'string'
                ? data.detail
                : 'Research failed. Check the company name and the server logs.';
            throw new Error(message);
        }

        showResult(data);
        $('status').textContent = data.status === 'partial'
            ? 'Research finished with warnings. Check the evidence below.'
            : 'Research finished.';
    } catch (error) {
        $('status').className = 'error';
        $('status').textContent = error.message;
        setCards('Status unavailable');
    } finally {
        $('submit').disabled = false;
    }
});

// 4. Download the report as a neat page that opens in any browser
$('download').addEventListener('click', () => {
    if (!result) return;

    const page = document.implementation.createHTMLDocument(`${result.company} sales brief`);
    page.head.insertAdjacentHTML('afterbegin', '<meta charset="UTF-8">');

    const style = page.createElement('style');
    style.textContent = 'body{font:15px/1.6 system-ui,sans-serif;max-width:900px;margin:40px auto;'
        + 'padding:0 20px;color:#17243a}h1,h3{line-height:1.3}table{width:100%;border-collapse:collapse}'
        + 'th,td{text-align:left;padding:8px;border-bottom:1px solid #dce3ec}';
    page.head.append(style);

    addText(page.body, 'h1', `${result.company}: sales research brief`);
    addText(page.body, 'p', `Researched on ${result.date}`);
    page.body.append(page.importNode($('report'), true));
    if (result.pitch) {
        addText(page.body, 'h2', 'Sales pitch (AI draft: check before sending)');
        page.body.append(page.importNode($('pitch'), true));
    }
    addText(page.body, 'h3', 'Key people');
    page.body.append(page.importNode($('contacts'), true));

    const content = `<!DOCTYPE html>\n${page.documentElement.outerHTML}`;
    const url = URL.createObjectURL(new Blob([content], { type: 'text/html' }));
    const fileName = result.company.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    makeDownload(url, `${fileName}-sales-brief.html`);
    URL.revokeObjectURL(url);
});

function makeDownload(url, fileName) {
    const link = makeLink(url, fileName);
    link.download = fileName;
    link.click();
}

checkServer();
