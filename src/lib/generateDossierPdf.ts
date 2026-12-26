import { CONTACT, type Locale } from './i18n';

export interface SpecRow {
  key: string;
  label: Record<string, string>;
  value: string;
}

export interface CatalogItem {
  id: string;
  code: string;
  slug: string;
  category: string;
  group: string;
  sectors: string[];
  sourcePage: number;
  isCustomModel: boolean;
  images: string[];
  drawing?: string;
  drawingClean?: string;
  hasTurkishTextInDrawing?: boolean;
  studioVisual?: string;
  technicalSlice?: string;
  specs: { key: string; val: string }[];
  specsTable?: SpecRow[];
  i18n: Record<Locale, { title: string; summary: string }>;
}

const GROUP_VISUAL_FALLBACK: Record<string, string> = {
  thermocouples: '/img/thermocouple-types.png',
  'rtd-pt100': '/img/resistance-thermometer.png',
  'transmitters-converters': '/img/temperature-transmitter.png',
  'controllers-indicators': '/img/pid-controller.png',
  'level-pressure': '/img/level-transmitter.png',
  'hardware-thermowells': '/img/comp-cable.png',
  'cables-connectors': '/img/serial-adapter.png',
  'portable-handheld': '/img/advanced-process-controller.png',
  'custom-rd': '/img/advanced-step-controller.png',
};

let cachedFontRegular: string | null = null;
let cachedFontBold: string | null = null;
let cachedLogoWhite: { dataUrl: string; w: number; h: number } | null = null;
let cachedLogoDark: { dataUrl: string; w: number; h: number } | null = null;

async function fetchFontAsBase64(url: string): Promise<string> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Font fetch failed: ${url}`);
  const buf = await res.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

async function registerJakartaFont(doc: any): Promise<string> {
  try {
    if (!cachedFontRegular) {
      cachedFontRegular = await fetchFontAsBase64('/fonts/PlusJakartaSans-Regular.ttf');
    }
    if (!cachedFontBold) {
      cachedFontBold = await fetchFontAsBase64('/fonts/PlusJakartaSans-Bold.ttf');
    }
    doc.addFileToVFS('PlusJakartaSans-Regular.ttf', cachedFontRegular);
    doc.addFont('PlusJakartaSans-Regular.ttf', 'PlusJakarta', 'normal');
    doc.addFileToVFS('PlusJakartaSans-Bold.ttf', cachedFontBold);
    doc.addFont('PlusJakartaSans-Bold.ttf', 'PlusJakarta', 'bold');
    return 'PlusJakarta';
  } catch (err) {
    console.warn('Could not embed PlusJakartaSans TTF:', err);
    return 'helvetica';
  }
}

async function loadSvgLogo(invertWhite: boolean): Promise<{ dataUrl: string; w: number; h: number } | null> {
  if (invertWhite && cachedLogoWhite) return cachedLogoWhite;
  if (!invertWhite && cachedLogoDark) return cachedLogoDark;
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const w = 960;
        const h = Math.max(1, Math.round((img.height / Math.max(1, img.width)) * w));
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        if (!ctx) return resolve(null);
        if (invertWhite) {
          ctx.filter = 'brightness(0) invert(1)';
        }
        ctx.drawImage(img, 0, 0, w, h);
        const result = { dataUrl: canvas.toDataURL('image/png'), w, h };
        if (invertWhite) cachedLogoWhite = result;
        else cachedLogoDark = result;
        resolve(result);
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => resolve(null);
    img.src = '/brand/tekon-logo.svg';
  });
}

async function loadImageOnBg(
  url: string,
  bgHex = '#FFFFFF',
  maxDim = 1100
): Promise<{ dataUrl: string; w: number; h: number } | null> {
  if (!url) return null;
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const canvas = document.createElement('canvas');
        const scale = Math.max(img.width, img.height) > maxDim ? maxDim / Math.max(img.width, img.height) : 1;
        canvas.width = Math.max(1, Math.round(img.width * scale));
        canvas.height = Math.max(1, Math.round(img.height * scale));
        const ctx = canvas.getContext('2d');
        if (!ctx) return resolve(null);
        ctx.fillStyle = bgHex;
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve({ dataUrl: canvas.toDataURL('image/jpeg', 0.9), w: canvas.width, h: canvas.height });
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

function drawFooterBar(doc: any, font: string, W: number, pageLabel?: string) {
  doc.setFillColor(6, 14, 26); // Deep steel-blue
  doc.rect(0, 279, W, 18, 'F');
  doc.setFillColor(0, 82, 255);
  doc.rect(0, 278.2, W, 0.9, 'F');

  doc.setFont(font, 'bold');
  doc.setFontSize(7.2);
  doc.setTextColor(255, 255, 255);
  doc.text(`EU: ${CONTACT.euName} · ${CONTACT.euPhoneDisplay} · ${CONTACT.euWeb}`, 14, 286.6);

  doc.setFont(font, 'normal');
  doc.setFontSize(6.6);
  doc.setTextColor(168, 186, 212);
  doc.text(`${CONTACT.legalName} · Nilüfer / Bursa · ${CONTACT.hqEmail}`, 14, 291.6);

  if (pageLabel) {
    doc.setFont(font, 'bold');
    doc.setFontSize(7.5);
    doc.setTextColor(147, 197, 253);
    doc.text(pageLabel, W - 14, 289.2, { align: 'right' });
  }
}

function drawRulerGridLines(doc: any, W: number, H: number) {
  doc.setDrawColor(22, 48, 82);
  doc.setLineWidth(0.18);
  for (let x = 20; x < W; x += 20) {
    doc.line(x, 0, x, H);
  }
  for (let y = 20; y < H; y += 20) {
    doc.line(0, y, W, y);
  }
  doc.setDrawColor(48, 98, 158);
  doc.setLineWidth(0.35);
  for (let x = 10; x < W; x += 10) {
    doc.line(x, 0, x, x % 50 === 0 ? 4.5 : 2.2);
  }
}

async function renderSingleProductPage(
  doc: any,
  font: string,
  item: CatalogItem,
  locale: Locale,
  pageTag: string
) {
  const W = 210;
  const tr = item.i18n[locale] || item.i18n.en;
  const specsRows =
    item.specsTable && item.specsTable.length > 0
      ? item.specsTable
      : (item.specs || []).map((s) => ({
          key: s.key,
          label: { en: s.key, tr: s.key },
          value: s.val,
        }));

  // Clean White Page
  doc.setFillColor(255, 255, 255);
  doc.rect(0, 0, W, 297, 'F');

  // Deep Steel-Blue Header + Official White Brand Logo
  doc.setFillColor(6, 14, 26);
  doc.rect(0, 0, W, 22, 'F');
  doc.setFillColor(0, 82, 255);
  doc.rect(0, 22, W, 1.2, 'F');

  const whiteLogo = await loadSvgLogo(true);
  if (whiteLogo) {
    const lh = 5.4;
    const lw = (whiteLogo.w / whiteLogo.h) * lh;
    doc.addImage(whiteLogo.dataUrl, 'PNG', 14, 8.3, lw, lh);
  } else {
    doc.setFont(font, 'bold');
    doc.setFontSize(14);
    doc.setTextColor(255, 255, 255);
    doc.text('TEKON', 14, 14);
  }

  doc.setFont(font, 'normal');
  doc.setFontSize(7.5);
  doc.setTextColor(178, 198, 226);
  doc.text(`TECHNICAL DATASHEET  ·  ${item.code}  ·  ${locale.toUpperCase()}`, W - 14, 13.8, {
    align: 'right',
  });

  // Model Code Pill
  doc.setFillColor(226, 62, 29);
  doc.roundedRect(14, 29, 32, 6.5, 1.5, 1.5, 'F');
  doc.setFont(font, 'bold');
  doc.setFontSize(7.5);
  doc.setTextColor(255, 255, 255);
  doc.text(item.code, 30, 33.4, { align: 'center' });

  doc.setFont(font, 'normal');
  doc.setFontSize(7.5);
  doc.setTextColor(100, 116, 139);
  doc.text(`ISO 9001 · IEC / DIN STANDARD`, W - 14, 33.4, { align: 'right' });

  // Title
  doc.setFont(font, 'bold');
  doc.setFontSize(16);
  doc.setTextColor(6, 14, 26);
  const titleLines = (doc.splitTextToSize(tr.title, W - 28) as string[]).slice(0, 2);
  doc.text(titleLines, 14, 45);
  let y = 45 + titleLines.length * 6.5 + 1;

  // Summary
  doc.setFont(font, 'normal');
  doc.setFontSize(8.6);
  doc.setTextColor(71, 85, 105);
  const sumLines = (doc.splitTextToSize(tr.summary, W - 28) as string[]).slice(0, 3);
  doc.text(sumLines, 14, y);
  y += sumLines.length * 4.3 + 5;

  // Zero Turkish Leak Check for right-hand visual box!
  const allowDrawing = locale === 'tr' || !item.hasTurkishTextInDrawing;
  const rightUrl = allowDrawing
    ? locale === 'tr'
      ? item.drawing || item.technicalSlice || ''
      : item.drawingClean || item.drawing || ''
    : item.studioVisual || GROUP_VISUAL_FALLBACK[item.group] || '/img/biz-kimiz.png';

  const photoUrl = item.images?.[0] || '';
  const [photoIm, rightIm] = await Promise.all([
    loadImageOnBg(photoUrl, '#F4F6F9', 900),
    loadImageOnBg(rightUrl, allowDrawing ? '#FFFFFF' : '#060E1A', 1100),
  ]);

  const boxH = 64;
  if (photoIm && rightIm) {
    // Left Photo Box (74mm)
    doc.setFillColor(244, 246, 249);
    doc.setDrawColor(226, 231, 239);
    doc.roundedRect(14, y, 74, boxH, 2.5, 2.5, 'FD');
    const pr = photoIm.w / photoIm.h;
    const pw = Math.min(64, (boxH - 10) * pr);
    const ph = pw / pr;
    doc.addImage(photoIm.dataUrl, 'JPEG', 14 + (74 - pw) / 2, y + (boxH - ph) / 2, pw, ph);

    // Right Box (104mm): Either clean universal dimensional drawing OR sleek midnight steel-blue visual
    if (allowDrawing) {
      doc.setFillColor(255, 255, 255);
      doc.setDrawColor(226, 231, 239);
      doc.roundedRect(92, y, 104, boxH, 2.5, 2.5, 'FD');
      const dr = rightIm.w / rightIm.h;
      let dw = 96;
      let dh = dw / dr;
      if (dh > boxH - 11) {
        dh = boxH - 11;
        dw = dh * dr;
      }
      doc.addImage(rightIm.dataUrl, 'JPEG', 92 + (104 - dw) / 2, y + 6 + (boxH - 10 - dh) / 2, dw, dh);
      doc.setFont(font, 'bold');
      doc.setFontSize(6.3);
      doc.setTextColor(0, 82, 255);
      doc.text(locale === 'tr' ? 'TEKNİK ÇİZİM / BAĞLANTI ŞEMASI' : 'DIMENSIONAL DRAWING (L / D / R)', 95, y + 4.4);
    } else {
      doc.setFillColor(6, 14, 26);
      doc.roundedRect(92, y, 104, boxH, 2.5, 'F');
      const dr = rightIm.w / rightIm.h;
      let dw = 104;
      let dh = dw / dr;
      if (dh > boxH) {
        dh = boxH;
        dw = dh * dr;
      }
      doc.addImage(rightIm.dataUrl, 'JPEG', 92 + (104 - dw) / 2, y + (boxH - dh) / 2, dw, dh);
      doc.setFillColor(6, 14, 26);
      doc.rect(92, y + boxH - 9, 104, 9, 'F');
      doc.setFont(font, 'bold');
      doc.setFontSize(6.3);
      doc.setTextColor(147, 197, 253);
      doc.text('TEKON ENGINEERING SERIES · FULL PINOUT ON COMMISSIONING DOC', 96, y + boxH - 3.3);
    }
    y += boxH + 7;
  }

  // Technical Specifications Table Header
  doc.setFillColor(6, 14, 26);
  doc.roundedRect(14, y, W - 28, 7.6, 1.2, 1.2, 'F');
  doc.setFont(font, 'bold');
  doc.setFontSize(7.6);
  doc.setTextColor(255, 255, 255);
  doc.text(
    locale === 'tr'
      ? 'TEKNİK ÖZELLİKLER'
      : locale === 'de'
        ? 'TECHNISCHE DATEN'
        : locale === 'es'
          ? 'ESPECIFICACIONES TÉCNICAS'
          : locale === 'fr'
            ? 'SPÉCIFICATIONS TECHNIQUES'
            : locale === 'it'
              ? 'SPECIFICHE TECNICHE'
              : 'TECHNICAL SPECIFICATIONS',
    18,
    y + 5.1
  );
  doc.setTextColor(147, 197, 253);
  doc.text(`${specsRows.length} PARAMETERS`, W - 18, y + 5.1, { align: 'right' });
  y += 8.4;

  // Zebra-striped Spec Rows
  const maxY = 260;
  specsRows.forEach((sp, idx) => {
    if (y > maxY) return;
    const labelText = sp.label?.[locale] || sp.label?.en || sp.key;
    const valLines = doc.splitTextToSize(String(sp.value), 104) as string[];
    const rowH = Math.max(6.6, valLines.length * 3.7 + 2.6);
    if (y + rowH > maxY + 6) return;

    if (idx % 2 === 1) {
      doc.setFillColor(244, 246, 249);
      doc.rect(14, y, W - 28, rowH, 'F');
    }
    doc.setDrawColor(232, 236, 242);
    doc.line(14, y + rowH, W - 14, y + rowH);

    doc.setFont(font, 'normal');
    doc.setFontSize(7.5);
    doc.setTextColor(71, 85, 105);
    doc.text(String(labelText).slice(0, 42), 18, y + 4.5);

    doc.setFont(font, 'bold');
    doc.setFontSize(7.5);
    doc.setTextColor(15, 23, 42);
    doc.text(valLines, W - 18, y + 4.5, { align: 'right' });
    y += rowH;
  });

  // Configuration Bar
  const isElec = [
    'head-transmitters',
    'rail-converters',
    'communication-adapters',
    'humidity-temperature-transmitters',
    'pid-temperature-controllers',
    'handheld-thermometers',
    'motorized-level-sensors',
    'pressure-transmitters',
  ].includes(item.category);

  const noteY = Math.max(y + 4, 261);
  if (noteY < 267) {
    doc.setFillColor(232, 240, 255);
    doc.roundedRect(14, noteY, W - 28, 11, 1.5, 1.5, 'F');
    doc.setFont(font, 'bold');
    doc.setFontSize(6.9);
    doc.setTextColor(0, 82, 255);
    doc.text('CUSTOM CONFIGURATION:', 18, noteY + 4.6);
    doc.setFont(font, 'normal');
    doc.setTextColor(30, 41, 59);
    doc.text(
      isElec
        ? 'Supply voltage, input sensor type, output range (4–20 mA / 0–10 V / HART), and alarm relays preset to order.'
        : 'Immersion length (L), diameter (D), process thread/flange (R), and signal output (4–20 mA / HART) configurable to order.',
      18,
      noteY + 8.5
    );
  }

  drawFooterBar(doc, font, W, pageTag);
}

export async function generateTechnicalDossierPdf(
  items: CatalogItem[],
  locale: Locale
): Promise<void> {
  if (!items.length) return;
  const { jsPDF } = await import('jspdf');
  const doc = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4', compress: true });
  const font = await registerJakartaFont(doc);
  const W = 210;
  const H = 297;

  // SINGLE PRODUCT -> Executive 1-Page A4 Datasheet
  if (items.length === 1) {
    await renderSingleProductPage(doc, font, items[0]!, locale, 'PAGE 01 / 01');
    doc.save(`Tekon-Datasheet-${items[0]!.code}-${locale.toUpperCase()}.pdf`);
    return;
  }

  const totalPages = items.length + 3;
  const [whiteLogo, coverVisual, introVisual] = await Promise.all([
    loadSvgLogo(true),
    loadImageOnBg('/img/biz-kimiz.png', '#060E1A', 1200),
    loadImageOnBg('/img/temperature-transmitter.png', '#060E1A', 900),
  ]);

  // 1. EXECUTIVE DEEP STEEL-BLUE COVER PAGE
  doc.setFillColor(6, 14, 26);
  doc.rect(0, 0, W, H, 'F');

  // Subtle cutting-mat drafting grid lines
  drawRulerGridLines(doc, W, H);

  // Right-half architectural photo fade panel
  if (coverVisual) {
    doc.setFillColor(12, 30, 53);
    doc.roundedRect(14, 152, W - 28, 86, 3, 3, 'F');
    const cr = coverVisual.w / coverVisual.h;
    const cw = W - 28;
    const ch = Math.min(86, cw / cr);
    doc.addImage(coverVisual.dataUrl, 'JPEG', 14, 152 + (86 - ch) / 2, cw, ch);
    doc.setDrawColor(96, 165, 250);
    doc.setLineWidth(0.35);
    doc.roundedRect(14, 152, W - 28, 86, 3, 3, 'S');
  }

  // Left Precision Blue Accent Spine
  doc.setFillColor(0, 82, 255);
  doc.rect(0, 0, 5.5, H, 'F');

  // Official White Tekon SVG Logo
  if (whiteLogo) {
    const lh = 13.5;
    const lw = (whiteLogo.w / whiteLogo.h) * lh;
    doc.addImage(whiteLogo.dataUrl, 'PNG', 18, 36, lw, lh);
  } else {
    doc.setFont(font, 'bold');
    doc.setFontSize(40);
    doc.setTextColor(255, 255, 255);
    doc.text('TEKON', 18, 48);
  }

  doc.setFont(font, 'bold');
  doc.setFontSize(8.5);
  doc.setTextColor(147, 197, 253);
  doc.text('EST. 2009  ·  ISO 9001  ·  IEC 60584 / IEC 60751', 18, 62);

  doc.setFillColor(226, 62, 29);
  doc.rect(18, 70, 38, 2.2, 'F');

  doc.setFont(font, 'bold');
  doc.setFontSize(30);
  doc.setTextColor(255, 255, 255);
  doc.text('Technical Product', 18, 92);
  doc.text('Catalog', 18, 106);

  doc.setFont(font, 'normal');
  doc.setFontSize(10.5);
  doc.setTextColor(190, 206, 230);
  const covSub = doc.splitTextToSize(
    'Thermocouples · RTD Pt100 · Programmable HART 4–20 mA Transmitters · PID Process Controllers · Level & Pressure Instrumentation · Custom R&D Sensors',
    162
  ) as string[];
  doc.text(covSub, 18, 118);

  // Bottom Cover Metadata Block
  doc.setFont(font, 'bold');
  doc.setFontSize(9.5);
  doc.setTextColor(255, 255, 255);
  doc.text(`${items.length} SELECTED INSTRUMENTS  ·  ${totalPages} PAGES  ·  ${locale.toUpperCase()}`, 18, 258);

  doc.setFont(font, 'normal');
  doc.setFontSize(8.3);
  doc.setTextColor(147, 197, 253);
  doc.text(`European Sales: ${CONTACT.euName}  |  ${CONTACT.euPhoneDisplay}  |  ${CONTACT.euWeb}`, 18, 268);
  doc.setTextColor(148, 163, 184);
  doc.text(`${CONTACT.legalName}  |  Nilüfer / Bursa / Türkiye`, 18, 275);

  // 2. CORPORATE OVERVIEW & TABLE OF CONTENTS
  doc.addPage();
  doc.setFillColor(255, 255, 255);
  doc.rect(0, 0, W, H, 'F');
  doc.setFillColor(6, 14, 26);
  doc.rect(0, 0, W, 22, 'F');
  doc.setFillColor(0, 82, 255);
  doc.rect(0, 22, W, 1.2, 'F');

  if (whiteLogo) {
    const lh = 5.4;
    const lw = (whiteLogo.w / whiteLogo.h) * lh;
    doc.addImage(whiteLogo.dataUrl, 'PNG', 14, 8.3, lw, lh);
  }
  doc.setFont(font, 'bold');
  doc.setFontSize(8);
  doc.setTextColor(147, 197, 253);
  doc.text('01  ·  COMPANY PROFILE & TABLE OF CONTENTS', W - 14, 13.8, { align: 'right' });

  doc.setFont(font, 'bold');
  doc.setFontSize(17);
  doc.setTextColor(6, 14, 26);
  doc.text(CONTACT.legalName, 14, 38);

  doc.setFont(font, 'normal');
  doc.setFontSize(8.8);
  doc.setTextColor(71, 85, 105);
  const corpText = doc.splitTextToSize(
    'Founded in 2009 in Bursa, Türkiye by experienced electronics and industrial control engineers, Tekon performs 100% in-house hardware, embedded software, and mechanical sensor R&D. Under ISO 9001 quality management and IEC 60584 / IEC 60751 standards, our 40+ specialists serve Iron & Steel, Aerospace & Defense, Cement, Ceramics, Petrochemical, Plastics, Automotive, Energy, Textile, and Food industries across Europe and worldwide.',
    122
  ) as string[];
  doc.text(corpText, 14, 46);

  if (introVisual) {
    doc.addImage(introVisual.dataUrl, 'JPEG', 142, 34, 54, 40);
    doc.setDrawColor(226, 231, 239);
    doc.rect(142, 34, 54, 40, 'S');
  }

  // Automatic TOC
  let ty = 86;
  doc.setFillColor(6, 14, 26);
  doc.roundedRect(14, ty, W - 28, 8, 1.2, 1.2, 'F');
  doc.setFont(font, 'bold');
  doc.setFontSize(7.6);
  doc.setTextColor(255, 255, 255);
  doc.text('#', 18, ty + 5.3);
  doc.text('MODEL', 28, ty + 5.3);
  doc.text('INSTRUMENT TITLE', 56, ty + 5.3);
  doc.text('PAGE', W - 18, ty + 5.3, { align: 'right' });
  ty += 9;

  items.forEach((it, idx) => {
    if (ty > 264) return;
    const trTitle = (it.i18n[locale] || it.i18n.en).title;
    doc.setDrawColor(232, 236, 242);
    doc.line(14, ty + 7.2, W - 14, ty + 7.2);

    doc.setFont(font, 'normal');
    doc.setFontSize(8);
    doc.setTextColor(100, 116, 139);
    doc.text(String(idx + 1).padStart(2, '0'), 18, ty + 5);

    doc.setFont(font, 'bold');
    doc.setTextColor(0, 82, 255);
    doc.text(it.code, 28, ty + 5);

    doc.setFont(font, 'normal');
    doc.setTextColor(15, 23, 42);
    const shortT = (doc.splitTextToSize(trTitle, 114) as string[])[0] || trTitle;
    doc.text(shortT, 56, ty + 5);

    doc.setFont(font, 'bold');
    doc.setTextColor(6, 14, 26);
    doc.text(String(idx + 3).padStart(2, '0'), W - 18, ty + 5, { align: 'right' });
    ty += 7.6;
  });

  drawFooterBar(doc, font, W, `PAGE 02 / ${String(totalPages).padStart(2, '0')}`);

  // 3. PRODUCT DATASHEET PAGES
  for (let i = 0; i < items.length; i++) {
    doc.addPage();
    await renderSingleProductPage(
      doc,
      font,
      items[i]!,
      locale,
      `PAGE ${String(i + 3).padStart(2, '0')} / ${String(totalPages).padStart(2, '0')}`
    );
  }

  // 4. EXECUTIVE BACK COVER WITH OFFICIAL CONTACT BLOCK
  doc.addPage();
  doc.setFillColor(6, 14, 26);
  doc.rect(0, 0, W, H, 'F');
  drawRulerGridLines(doc, W, H);
  doc.setFillColor(0, 82, 255);
  doc.rect(0, H - 8, W, 8, 'F');

  if (whiteLogo) {
    const lh = 12;
    const lw = (whiteLogo.w / whiteLogo.h) * lh;
    doc.addImage(whiteLogo.dataUrl, 'PNG', (W - lw) / 2, 88, lw, lh);
  }

  doc.setFont(font, 'bold');
  doc.setFontSize(11);
  doc.setTextColor(255, 255, 255);
  doc.text(CONTACT.legalName, W / 2, 116, { align: 'center' });

  doc.setFillColor(12, 30, 53);
  doc.setDrawColor(60, 120, 195);
  doc.setLineWidth(0.3);
  doc.roundedRect(24, 134, W - 48, 38, 3, 3, 'FD');
  doc.setFont(font, 'bold');
  doc.setFontSize(8.2);
  doc.setTextColor(147, 197, 253);
  doc.text('EUROPEAN SALES & ENGINEERING', W / 2, 145, { align: 'center' });
  doc.setFontSize(15);
  doc.setTextColor(255, 255, 255);
  doc.text(CONTACT.euName, W / 2, 155, { align: 'center' });
  doc.setFont(font, 'normal');
  doc.setFontSize(10.5);
  doc.setTextColor(226, 232, 240);
  doc.text(`Tel / WhatsApp: ${CONTACT.euPhoneDisplay}   |   ${CONTACT.euWeb}`, W / 2, 164, { align: 'center' });

  doc.setFillColor(12, 30, 53);
  doc.roundedRect(24, 182, W - 48, 42, 3, 3, 'FD');
  doc.setFont(font, 'bold');
  doc.setFontSize(8.2);
  doc.setTextColor(147, 197, 253);
  doc.text('HEADQUARTERS, R&D & MANUFACTURING PLANT', W / 2, 193, { align: 'center' });
  doc.setFont(font, 'normal');
  doc.setFontSize(9.5);
  doc.setTextColor(226, 232, 240);
  doc.text(CONTACT.hqAddress, W / 2, 203, { align: 'center' });
  doc.text(`Tel: ${CONTACT.hqPhone}   |   Fax: ${CONTACT.hqFax}`, W / 2, 211, { align: 'center' });
  doc.setFont(font, 'bold');
  doc.setTextColor(255, 255, 255);
  doc.text(CONTACT.hqEmail, W / 2, 219, { align: 'center' });

  doc.setFillColor(226, 62, 29);
  doc.roundedRect(62, 238, 86, 12, 2, 2, 'F');
  doc.setFont(font, 'bold');
  doc.setFontSize(9.5);
  doc.setTextColor(255, 255, 255);
  doc.text('TEKONTECH.EU', W / 2, 245.7, { align: 'center' });

  doc.save(`Tekon-Technical-Catalog-${locale.toUpperCase()}.pdf`);
}
