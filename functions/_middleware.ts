const COUNTRY_TO_LOCALE: Record<string, string> = {
  DE: 'de', AT: 'de', CH: 'de', LI: 'de',
  ES: 'es', MX: 'es', AR: 'es', CO: 'es', CL: 'es', PE: 'es',
  TR: 'tr', AZ: 'tr',
  FR: 'fr', BE: 'fr', LU: 'fr', MC: 'fr',
  IT: 'it', SM: 'it',
};

const SOCIAL_BOT_RE =
  /whatsapp|facebookexternalhit|facebot|linkedinbot|twitterbot|slackbot|telegrambot|discordbot|pinterest|googlebot|bingbot|applebot/i;

export const onRequest = async (context: {
  request: Request & { cf?: { country?: string } };
  next: () => Promise<Response>;
}) => {
  const url = new URL(context.request.url);

  if (url.pathname === '/' || url.pathname === '' || url.pathname === '/index.html') {
    const ua = context.request.headers.get('user-agent') || '';
    // Bypass Geo-IP redirect for WhatsApp / LinkedIn / social crawlers so bare tekontech.eu renders a rich 200 OK OG card!
    if (SOCIAL_BOT_RE.test(ua)) {
      return context.next();
    }

    const cookie = context.request.headers.get('cookie') || '';
    const savedMatch = cookie.match(/tekon_locale=(en|de|es|fr|it|tr)/);
    if (savedMatch) {
      return new Response(null, {
        status: 302,
        headers: {
          Location: `${url.origin}/${savedMatch[1]}/`,
          'Cache-Control': 'no-store, no-cache, must-revalidate',
          Vary: 'Cookie, Accept-Language',
        },
      });
    }

    const country = (context.request.cf?.country || '').toUpperCase();
    const acceptLang = (context.request.headers.get('accept-language') || '').slice(0, 2).toLowerCase();
    const target =
      COUNTRY_TO_LOCALE[country] ||
      (['en', 'de', 'es', 'fr', 'it', 'tr'].includes(acceptLang) ? acceptLang : 'en');

    return new Response(null, {
      status: 302,
      headers: {
        Location: `${url.origin}/${target}/`,
        'Cache-Control': 'no-store, no-cache, must-revalidate',
        Vary: 'Cookie, Accept-Language',
      },
    });
  }

  return context.next();
};
