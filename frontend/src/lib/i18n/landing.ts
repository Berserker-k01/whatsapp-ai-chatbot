/**
 * Texts of the public landing page, in the four UI languages.
 * Kept apart from the app dictionaries: only the landing page loads them.
 * Every claim here matches what the product does (no invented prices, numbers or testimonials).
 */
import type { Locale } from "@/lib/i18n";

export type ChatLine = { from: "in" | "out"; text: string } | { from: "invoice"; number: string; lines: [string, string][]; total: string };

type InboxRow = { name: string; preview: string; human: boolean };

const en = {
  meta: { business: "Awa's Boutique", online: "online", typing: "typing…", placeholder: "Message" },
  nav: { product: "Product", how: "Getting started", pricing: "Credits", faq: "FAQ", login: "Log in", start: "Create an account", dashboard: "Open my dashboard" },
  hero: {
    kicker: "For shops that sell on WhatsApp",
    title: "Your customers write on WhatsApp.",
    titleEm: "Wasell answers them.",
    subtitle:
      "Prices, stock, invoices: the assistant answers with your shop's real information, at any hour. When a question needs a real person, it hands the conversation to you.",
    primary: "Create my account",
    secondary: "See an example",
    note: "100 credits offered at sign-up",
  },
  chat: [
    { from: "in", text: "Hello! Do you have the wax dress in size M?" },
    { from: "out", text: "Hello 👋 Yes, the wax dress is available in M for $25. 4 left in stock. Shall I put one aside for you?" },
    { from: "in", text: "Yes please, can you deliver downtown?" },
    { from: "out", text: "Of course! Delivery is free from $35, otherwise $3. Here is your invoice 👇" },
    { from: "invoice", number: "INV-00042", lines: [["Wax dress (M) × 1", "$25.00"], ["Delivery", "$3.00"]], total: "$28.00" },
    { from: "in", text: "Perfect, thank you! 🙏" },
  ] as ChatLine[],
  sectors: {
    title: "Made for the businesses customers message every day",
    items: ["Tailoring", "Street food", "Florists", "Pharmacies", "Markets"],
  },
  answer: {
    kicker: "Answer",
    title: "Replies that come from your catalog, not from thin air",
    text: "The assistant reads your items, prices, stock and documents before it answers. It replies in the language the customer writes in.",
    points: ["Never quotes a price you have not set", "Suggests an alternative when an item is out of stock", "Learns from your price lists, FAQs and policies"],
    prompt: "Pick a question a customer might ask:",
  },
  demo: {
    chips: [
      { q: "What are your opening hours?", a: "We are open Monday to Saturday, 9 am to 7 pm, and closed on Sundays. You can order here any time 😊" },
      { q: "How much is the leather bag?", a: "The leather bag is $40, but it is out of stock right now. Would you like the wax dress ($25) instead, or should I let you know when the bag is back?" },
      { q: "Can I pay on delivery?", a: "Yes: you can pay cash or by mobile money on delivery. I can prepare your invoice now if you like." },
      { q: "I want to talk to a person", a: "Of course, a member of our team will answer you very shortly.", handoff: true },
    ],
    handoff: "Handed over to Moussa. The assistant stops replying.",
    again: "Try another question",
  },
  billing: {
    kicker: "Sell",
    title: "The invoice leaves with the conversation",
    text: "Sale invoices, purchase bills and payments in one place. Stock goes down when you sell and up when you buy, without a spreadsheet.",
    points: ["Send an invoice on WhatsApp in one click", "Configurable taxes and 162 currencies", "Receivables and margin at a glance"],
    stockTitle: "Stock",
    stock: [["Wax dress (M)", "4"], ["Leather bag", "0"], ["Wax fabric, 6 yards", "12"]] as [string, string][],
    out: "Out of stock",
  },
  team: {
    kicker: "Hand over",
    title: "Your team takes over when it matters",
    text: "All conversations land in one shared inbox. If a customer asks for a person or is unhappy, the assistant steps back and a team member replies.",
    points: ["Human and AI agents in the same inbox", "The person who replies is assigned automatically", "Hand the conversation back to the assistant when you are done"],
    inboxTitle: "Inbox",
    inbox: [
      { name: "Fatou", preview: "Do you deliver on Sundays?", human: false },
      { name: "Ibrahim", preview: "I want to talk to someone", human: true },
      { name: "Clara", preview: "Got the invoice, thanks!", human: false },
    ] as InboxRow[],
    ai: "Assistant",
    human: "Moussa",
  },
  more: {
    title: "Also in Wasell",
    items: [
      { title: "Documents", text: "Upload PDF, Word or Excel files. The assistant uses them to answer." },
      { title: "Campaigns", text: "Approved WhatsApp templates sent to tagged contacts, with delivery and read reports." },
      { title: "Reports", text: "Sales, best sellers, receivables. Ask the dashboard “How much did I sell today?”" },
    ],
  },
  steps: {
    kicker: "Getting started",
    title: "Three steps, no technician",
    items: [
      { title: "Create your account", text: "Your business name, currency and language. 100 credits are offered to start." },
      { title: "Add what you sell", text: "Items with prices and stock, and your documents if you have some." },
      { title: "Share your link", text: "Your WhatsApp link and QR code are ready at once. Put them on your page, your bags, your counter." },
    ],
  },
  numbers: {
    kicker: "Your WhatsApp number",
    title: "Start on ours, move to yours when you are ready",
    shared: {
      badge: "Right away",
      title: "Wasell shared number",
      text: "No setup. Customers reach you through your own link or QR code, and the assistant introduces your business.",
      points: ["Active as soon as you sign up", "Your link and QR code to share", "Nothing to install"],
    },
    own: {
      badge: "When you grow",
      title: "Your own number",
      text: "Connect it in one click with your Facebook account. Customers see your business name.",
      points: ["Your name and your number", "Broadcast campaigns", "Can stay on the WhatsApp Business app"],
    },
  },
  world: {
    kicker: "Any language, any currency",
    title: "Your customer writes in Russian? The answer is in Russian.",
    text: "The assistant replies in the customer's language. Prices and invoices work in 162 currencies, and the dashboard can show amounts converted at the day's rate.",
    chips: ["Français", "English", "Español", "Русский", "Português", "Kiswahili", "العربية", "Deutsch"],
    chipsNote: "The dashboard is in French, English, Spanish and Russian. The assistant answers in the language each customer uses.",
  },
  pricing: {
    kicker: "Credits",
    title: "You pay for what the assistant does",
    subtitle: "No setup fee. A credit is used when the AI works for you.",
    free: "100 credits",
    freeLabel: "offered at sign-up",
    points: [
      "1 credit = 1 AI reply sent on WhatsApp",
      "Your team's replies cost nothing",
      "Invoices, stock, inbox and reports included",
      "1 credit per campaign message",
      "Top up whenever you need",
    ],
    cta: "Get my 100 credits",
  },
  faq: {
    title: "Questions we get often",
    items: [
      { q: "Do I need a WhatsApp Business number?", a: "No. You start on the shared Wasell number with your own link and QR code. When you are ready, connect your own number in one click." },
      { q: "Can I keep using the WhatsApp Business app?", a: "Yes. When connecting your number, tick the option for the WhatsApp Business app: you keep using it on your phone and the assistant answers alongside it (subject to Meta's eligibility rules)." },
      { q: "Can the AI make up prices?", a: "It only uses your catalog, your stock and your documents. When it does not know, it says so and offers to put the customer in touch with your team." },
      { q: "What if a customer wants to talk to a person?", a: "The conversation is handed over to your team in the inbox, the AI stops answering, and the team member who replies is assigned automatically." },
      { q: "Which languages and currencies?", a: "The assistant answers in the customer's language. The dashboard is in French, English, Spanish and Russian, and amounts work in 162 currencies." },
      { q: "Is my data kept separate?", a: "Each business has its own space: customers, documents and conversations are never shared with other businesses." },
    ],
  },
  cta: { title: "Open your shop on WhatsApp today", text: "Create your account, add a few items and share your link.", button: "Create my account" },
  footer: {
    tagline: "Billing, stock and an AI assistant for your business, on WhatsApp.",
    rights: "All rights reserved.",
    credits: "Photos",
  },
};

export type LandingDict = typeof en;

const fr: LandingDict = {
  meta: { business: "Boutique Awa", online: "en ligne", typing: "écrit…", placeholder: "Message" },
  nav: { product: "Produit", how: "Démarrer", pricing: "Crédits", faq: "FAQ", login: "Se connecter", start: "Créer un compte", dashboard: "Ouvrir mon tableau de bord" },
  hero: {
    kicker: "Pour les commerces qui vendent sur WhatsApp",
    title: "Vos clients vous écrivent sur WhatsApp.",
    titleEm: "Wasell leur répond.",
    subtitle:
      "Prix, stock, factures : l'assistant répond avec les vraies informations de votre boutique, à toute heure. Quand une question demande une vraie personne, il vous passe la conversation.",
    primary: "Créer mon compte",
    secondary: "Voir un exemple",
    note: "100 crédits offerts à l'inscription",
  },
  chat: [
    { from: "in", text: "Bonjour ! Vous avez la robe wax en taille M ?" },
    { from: "out", text: "Bonjour 👋 Oui, la robe wax est disponible en M à 15 000 F CFA. Il en reste 4. Je vous en mets une de côté ?" },
    { from: "in", text: "Oui svp, vous livrez à Dakar ?" },
    { from: "out", text: "Bien sûr ! Livraison gratuite dès 20 000 F CFA, sinon 1 500 F CFA. Voici votre facture 👇" },
    { from: "invoice", number: "INV-00042", lines: [["Robe wax (M) × 1", "15 000 F CFA"], ["Livraison", "1 500 F CFA"]], total: "16 500 F CFA" },
    { from: "in", text: "Parfait, merci ! 🙏" },
  ],
  sectors: {
    title: "Pensé pour les commerces à qui les clients écrivent tous les jours",
    items: ["Couture", "Restauration", "Fleuristes", "Pharmacies", "Marchés"],
  },
  answer: {
    kicker: "Répondre",
    title: "Des réponses tirées de votre catalogue, pas inventées",
    text: "Avant de répondre, l'assistant consulte vos articles, vos prix, votre stock et vos documents. Il répond dans la langue du client.",
    points: ["Ne donne jamais un prix que vous n'avez pas fixé", "Propose une alternative quand un article est en rupture", "S'appuie sur vos tarifs, FAQ et conditions"],
    prompt: "Choisissez une question qu'un client pourrait poser :",
  },
  demo: {
    chips: [
      { q: "Quels sont vos horaires ?", a: "Nous sommes ouverts du lundi au samedi, de 9 h à 19 h, et fermés le dimanche. Vous pouvez commander ici à tout moment 😊" },
      { q: "Combien coûte le sac en cuir ?", a: "Le sac en cuir est à 25 000 F CFA, mais il est en rupture pour le moment. Voulez-vous la robe wax (15 000 F CFA) à la place, ou que je vous prévienne dès son retour ?" },
      { q: "Je peux payer à la livraison ?", a: "Oui : vous pouvez payer en espèces ou par mobile money à la livraison. Je peux préparer votre facture tout de suite si vous voulez." },
      { q: "Je veux parler à quelqu'un", a: "Bien sûr, un membre de notre équipe vous répond très vite.", handoff: true },
    ],
    handoff: "Transférée à Moussa. L'assistant ne répond plus.",
    again: "Essayez une autre question",
  },
  billing: {
    kicker: "Vendre",
    title: "La facture part avec la conversation",
    text: "Factures de vente, factures d'achat et paiements au même endroit. Le stock baisse quand vous vendez et remonte quand vous achetez, sans tableur.",
    points: ["Envoyez une facture sur WhatsApp en un clic", "Taxes configurables et 162 devises", "Impayés et marge d'un coup d'œil"],
    stockTitle: "Stock",
    stock: [["Robe wax (M)", "4"], ["Sac en cuir", "0"], ["Pagne wax 6 yards", "12"]],
    out: "Rupture",
  },
  team: {
    kicker: "Passer la main",
    title: "Votre équipe prend le relais quand il le faut",
    text: "Toutes les conversations arrivent dans une boîte de réception partagée. Si un client demande une personne ou n'est pas content, l'assistant se retire et un membre de l'équipe répond.",
    points: ["Agents IA et agents humains dans la même boîte", "La personne qui répond est assignée automatiquement", "Rendez la conversation à l'assistant quand vous avez fini"],
    inboxTitle: "Boîte de réception",
    inbox: [
      { name: "Fatou", preview: "Vous livrez le dimanche ?", human: false },
      { name: "Ibrahim", preview: "Je veux parler à quelqu'un", human: true },
      { name: "Clara", preview: "Bien reçu la facture, merci !", human: false },
    ],
    ai: "Assistant",
    human: "Moussa",
  },
  more: {
    title: "Aussi dans Wasell",
    items: [
      { title: "Documents", text: "Importez des fichiers PDF, Word ou Excel. L'assistant s'en sert pour répondre." },
      { title: "Campagnes", text: "Des modèles WhatsApp approuvés envoyés à vos contacts par étiquette, avec rapports de remise et de lecture." },
      { title: "Rapports", text: "Ventes, meilleures ventes, impayés. Demandez au tableau de bord : « Combien j'ai vendu aujourd'hui ? »" },
    ],
  },
  steps: {
    kicker: "Démarrer",
    title: "Trois étapes, sans technicien",
    items: [
      { title: "Créez votre compte", text: "Le nom de votre commerce, votre devise et votre langue. 100 crédits offerts pour démarrer." },
      { title: "Ajoutez ce que vous vendez", text: "Vos articles avec prix et stock, et vos documents si vous en avez." },
      { title: "Partagez votre lien", text: "Votre lien WhatsApp et votre QR code sont prêts tout de suite. Mettez-les sur votre page, vos sacs, votre comptoir." },
    ],
  },
  numbers: {
    kicker: "Votre numéro WhatsApp",
    title: "Commencez sur le nôtre, passez au vôtre quand vous êtes prêt",
    shared: {
      badge: "Tout de suite",
      title: "Numéro partagé Wasell",
      text: "Aucune configuration. Vos clients vous joignent par votre lien ou votre QR code, et l'assistant présente votre commerce.",
      points: ["Actif dès l'inscription", "Votre lien et votre QR code à partager", "Rien à installer"],
    },
    own: {
      badge: "Quand vous grandissez",
      title: "Votre propre numéro",
      text: "Connectez-le en un clic avec votre compte Facebook. Vos clients voient le nom de votre entreprise.",
      points: ["Votre nom et votre numéro", "Campagnes de diffusion", "Peut rester sur l'app WhatsApp Business"],
    },
  },
  world: {
    kicker: "Toutes les langues, toutes les devises",
    title: "Votre client écrit en russe ? La réponse est en russe.",
    text: "L'assistant répond dans la langue du client. Prix et factures fonctionnent dans 162 devises, et le tableau de bord peut afficher les montants convertis au taux du jour.",
    chips: ["Français", "English", "Español", "Русский", "Português", "Kiswahili", "العربية", "Deutsch"],
    chipsNote: "Le tableau de bord est en français, anglais, espagnol et russe. L'assistant répond dans la langue de chaque client.",
  },
  pricing: {
    kicker: "Crédits",
    title: "Vous payez ce que fait l'assistant",
    subtitle: "Pas de frais d'installation. Un crédit est utilisé quand l'IA travaille pour vous.",
    free: "100 crédits",
    freeLabel: "offerts à l'inscription",
    points: [
      "1 crédit = 1 réponse IA envoyée sur WhatsApp",
      "Les réponses de votre équipe ne coûtent rien",
      "Factures, stock, boîte de réception et rapports inclus",
      "1 crédit par message de campagne",
      "Rechargez quand vous voulez",
    ],
    cta: "Obtenir mes 100 crédits",
  },
  faq: {
    title: "Les questions qu'on nous pose souvent",
    items: [
      { q: "Faut-il un numéro WhatsApp Business ?", a: "Non. Vous démarrez sur le numéro partagé Wasell avec votre propre lien et votre QR code. Quand vous êtes prêt, connectez votre numéro en un clic." },
      { q: "Puis-je continuer à utiliser l'app WhatsApp Business ?", a: "Oui. En connectant votre numéro, cochez l'option pour l'app WhatsApp Business : vous continuez à l'utiliser sur votre téléphone et l'assistant répond en parallèle (selon les conditions d'éligibilité de Meta)." },
      { q: "L'IA peut-elle inventer des prix ?", a: "Elle utilise uniquement votre catalogue, votre stock et vos documents. Quand elle ne sait pas, elle le dit et propose de mettre le client en contact avec votre équipe." },
      { q: "Et si un client veut parler à une personne ?", a: "La conversation passe à votre équipe dans la boîte de réception, l'IA arrête de répondre, et le membre de l'équipe qui répond est assigné automatiquement." },
      { q: "Quelles langues et quelles devises ?", a: "L'assistant répond dans la langue du client. Le tableau de bord est en français, anglais, espagnol et russe, et les montants fonctionnent dans 162 devises." },
      { q: "Mes données sont-elles séparées ?", a: "Chaque entreprise a son propre espace : clients, documents et conversations ne sont jamais partagés avec d'autres entreprises." },
    ],
  },
  cta: { title: "Ouvrez votre boutique sur WhatsApp dès aujourd'hui", text: "Créez votre compte, ajoutez quelques articles et partagez votre lien.", button: "Créer mon compte" },
  footer: {
    tagline: "Facturation, stock et un assistant IA pour votre entreprise, sur WhatsApp.",
    rights: "Tous droits réservés.",
    credits: "Photos",
  },
};

const es: LandingDict = {
  meta: { business: "Boutique Awa", online: "en línea", typing: "escribiendo…", placeholder: "Mensaje" },
  nav: { product: "Producto", how: "Empezar", pricing: "Créditos", faq: "Preguntas", login: "Iniciar sesión", start: "Crear una cuenta", dashboard: "Abrir mi panel" },
  hero: {
    kicker: "Para los negocios que venden por WhatsApp",
    title: "Tus clientes te escriben por WhatsApp.",
    titleEm: "Wasell les responde.",
    subtitle:
      "Precios, stock, facturas: el asistente responde con la información real de tu tienda, a cualquier hora. Cuando una pregunta necesita a una persona, te pasa la conversación.",
    primary: "Crear mi cuenta",
    secondary: "Ver un ejemplo",
    note: "100 créditos de regalo al registrarte",
  },
  chat: [
    { from: "in", text: "¡Hola! ¿Tienen el vestido wax en talla M?" },
    { from: "out", text: "¡Hola 👋! Sí, el vestido wax está disponible en M a 23 €. Quedan 4. ¿Te reservo uno?" },
    { from: "in", text: "Sí, por favor. ¿Envían al centro?" },
    { from: "out", text: "¡Claro! El envío es gratis desde 30 €, si no cuesta 3 €. Aquí tienes tu factura 👇" },
    { from: "invoice", number: "INV-00042", lines: [["Vestido wax (M) × 1", "23,00 €"], ["Envío", "3,00 €"]], total: "26,00 €" },
    { from: "in", text: "¡Perfecto, gracias! 🙏" },
  ],
  sectors: {
    title: "Pensado para los negocios a los que los clientes escriben cada día",
    items: ["Costura", "Comida", "Floristerías", "Farmacias", "Mercados"],
  },
  answer: {
    kicker: "Responder",
    title: "Respuestas que salen de tu catálogo, no inventadas",
    text: "Antes de responder, el asistente consulta tus artículos, precios, stock y documentos. Responde en el idioma en que escribe el cliente.",
    points: ["Nunca da un precio que no hayas fijado", "Propone una alternativa si un artículo está agotado", "Se apoya en tus tarifas, preguntas frecuentes y condiciones"],
    prompt: "Elige una pregunta que podría hacer un cliente:",
  },
  demo: {
    chips: [
      { q: "¿Cuál es vuestro horario?", a: "Abrimos de lunes a sábado, de 9:00 a 19:00, y cerramos el domingo. Puedes pedir por aquí en cualquier momento 😊" },
      { q: "¿Cuánto cuesta el bolso de piel?", a: "El bolso de piel cuesta 38 €, pero ahora mismo está agotado. ¿Te interesa el vestido wax (23 €) o prefieres que te avise cuando vuelva?" },
      { q: "¿Puedo pagar a la entrega?", a: "Sí: puedes pagar en efectivo o con pago móvil a la entrega. Si quieres, preparo tu factura ahora." },
      { q: "Quiero hablar con una persona", a: "Claro, una persona de nuestro equipo te responderá enseguida.", handoff: true },
    ],
    handoff: "Transferida a Moussa. El asistente deja de responder.",
    again: "Prueba otra pregunta",
  },
  billing: {
    kicker: "Vender",
    title: "La factura sale con la conversación",
    text: "Facturas de venta, facturas de compra y pagos en un solo lugar. El stock baja cuando vendes y sube cuando compras, sin hojas de cálculo.",
    points: ["Envía una factura por WhatsApp en un clic", "Impuestos configurables y 162 monedas", "Cobros pendientes y margen de un vistazo"],
    stockTitle: "Stock",
    stock: [["Vestido wax (M)", "4"], ["Bolso de piel", "0"], ["Tela wax, 6 yardas", "12"]],
    out: "Agotado",
  },
  team: {
    kicker: "Pasar el relevo",
    title: "Tu equipo toma el relevo cuando hace falta",
    text: "Todas las conversaciones llegan a una bandeja compartida. Si un cliente pide una persona o no está contento, el asistente se retira y alguien del equipo responde.",
    points: ["Agentes de IA y humanos en la misma bandeja", "Quien responde queda asignado automáticamente", "Devuelve la conversación al asistente cuando termines"],
    inboxTitle: "Bandeja de entrada",
    inbox: [
      { name: "Fatou", preview: "¿Entregáis los domingos?", human: false },
      { name: "Ibrahim", preview: "Quiero hablar con alguien", human: true },
      { name: "Clara", preview: "Recibí la factura, ¡gracias!", human: false },
    ],
    ai: "Asistente",
    human: "Moussa",
  },
  more: {
    title: "También en Wasell",
    items: [
      { title: "Documentos", text: "Sube archivos PDF, Word o Excel. El asistente los usa para responder." },
      { title: "Campañas", text: "Plantillas de WhatsApp aprobadas enviadas a tus contactos por etiqueta, con informes de entrega y lectura." },
      { title: "Informes", text: "Ventas, más vendidos, cobros pendientes. Pregunta al panel: «¿Cuánto vendí hoy?»" },
    ],
  },
  steps: {
    kicker: "Empezar",
    title: "Tres pasos, sin técnico",
    items: [
      { title: "Crea tu cuenta", text: "El nombre de tu negocio, tu moneda y tu idioma. Te regalamos 100 créditos para empezar." },
      { title: "Añade lo que vendes", text: "Tus artículos con precio y stock, y tus documentos si los tienes." },
      { title: "Comparte tu enlace", text: "Tu enlace de WhatsApp y tu código QR están listos al momento. Ponlos en tu página, tus bolsas, tu mostrador." },
    ],
  },
  numbers: {
    kicker: "Tu número de WhatsApp",
    title: "Empieza en el nuestro y pasa al tuyo cuando quieras",
    shared: {
      badge: "Al momento",
      title: "Número compartido Wasell",
      text: "Sin configuración. Tus clientes te contactan con tu enlace o tu código QR, y el asistente presenta tu negocio.",
      points: ["Activo desde el registro", "Tu enlace y tu código QR para compartir", "Nada que instalar"],
    },
    own: {
      badge: "Cuando crezcas",
      title: "Tu propio número",
      text: "Conéctalo en un clic con tu cuenta de Facebook. Tus clientes ven el nombre de tu empresa.",
      points: ["Tu nombre y tu número", "Campañas de difusión", "Puede seguir en la app WhatsApp Business"],
    },
  },
  world: {
    kicker: "Todos los idiomas, todas las monedas",
    title: "¿Tu cliente escribe en ruso? La respuesta llega en ruso.",
    text: "El asistente responde en el idioma del cliente. Precios y facturas funcionan en 162 monedas, y el panel puede mostrar los importes convertidos al tipo del día.",
    chips: ["Français", "English", "Español", "Русский", "Português", "Kiswahili", "العربية", "Deutsch"],
    chipsNote: "El panel está en francés, inglés, español y ruso. El asistente responde en el idioma de cada cliente.",
  },
  pricing: {
    kicker: "Créditos",
    title: "Pagas lo que hace el asistente",
    subtitle: "Sin cuota de alta. Se usa un crédito cuando la IA trabaja para ti.",
    free: "100 créditos",
    freeLabel: "de regalo al registrarte",
    points: [
      "1 crédito = 1 respuesta de IA enviada por WhatsApp",
      "Las respuestas de tu equipo no cuestan nada",
      "Facturas, stock, bandeja e informes incluidos",
      "1 crédito por mensaje de campaña",
      "Recarga cuando lo necesites",
    ],
    cta: "Conseguir mis 100 créditos",
  },
  faq: {
    title: "Las preguntas que más nos hacen",
    items: [
      { q: "¿Necesito un número de WhatsApp Business?", a: "No. Empiezas en el número compartido de Wasell con tu propio enlace y código QR. Cuando quieras, conecta tu número en un clic." },
      { q: "¿Puedo seguir usando la app WhatsApp Business?", a: "Sí. Al conectar tu número, marca la opción de la app WhatsApp Business: sigues usándola en tu teléfono y el asistente responde en paralelo (según los requisitos de Meta)." },
      { q: "¿Puede la IA inventarse precios?", a: "Solo usa tu catálogo, tu stock y tus documentos. Si no sabe algo, lo dice y ofrece poner al cliente en contacto con tu equipo." },
      { q: "¿Y si un cliente quiere hablar con una persona?", a: "La conversación pasa a tu equipo en la bandeja de entrada, la IA deja de responder y quien responde queda asignado automáticamente." },
      { q: "¿Qué idiomas y monedas?", a: "El asistente responde en el idioma del cliente. El panel está en francés, inglés, español y ruso, y los importes funcionan en 162 monedas." },
      { q: "¿Mis datos están separados?", a: "Cada empresa tiene su propio espacio: clientes, documentos y conversaciones nunca se comparten con otras empresas." },
    ],
  },
  cta: { title: "Abre tu tienda en WhatsApp hoy mismo", text: "Crea tu cuenta, añade algunos artículos y comparte tu enlace.", button: "Crear mi cuenta" },
  footer: {
    tagline: "Facturación, inventario y un asistente de IA para tu empresa, en WhatsApp.",
    rights: "Todos los derechos reservados.",
    credits: "Fotos",
  },
};

const ru: LandingDict = {
  meta: { business: "Бутик Авы", online: "в сети", typing: "печатает…", placeholder: "Сообщение" },
  nav: { product: "Продукт", how: "Как начать", pricing: "Кредиты", faq: "Вопросы", login: "Войти", start: "Создать аккаунт", dashboard: "Открыть панель" },
  hero: {
    kicker: "Для магазинов, которые продают в WhatsApp",
    title: "Клиенты пишут вам в WhatsApp.",
    titleEm: "Wasell им отвечает.",
    subtitle:
      "Цены, остатки, счета: ассистент отвечает по реальным данным вашего магазина в любое время. Если вопрос требует живого человека, он передаёт диалог вам.",
    primary: "Создать аккаунт",
    secondary: "Посмотреть пример",
    note: "100 кредитов в подарок при регистрации",
  },
  chat: [
    { from: "in", text: "Здравствуйте! Есть платье из вакса размера M?" },
    { from: "out", text: "Здравствуйте 👋 Да, платье из вакса есть в размере M за 2 300 ₽. Осталось 4 штуки. Отложить для вас?" },
    { from: "in", text: "Да, пожалуйста. Доставите в центр?" },
    { from: "out", text: "Конечно! Доставка бесплатная от 3 000 ₽, иначе 300 ₽. Вот ваш счёт 👇" },
    { from: "invoice", number: "INV-00042", lines: [["Платье из вакса (M) × 1", "2 300 ₽"], ["Доставка", "300 ₽"]], total: "2 600 ₽" },
    { from: "in", text: "Отлично, спасибо! 🙏" },
  ],
  sectors: {
    title: "Для бизнеса, которому клиенты пишут каждый день",
    items: ["Ателье", "Уличная еда", "Цветы", "Аптеки", "Рынки"],
  },
  answer: {
    kicker: "Отвечать",
    title: "Ответы из вашего каталога, а не из воздуха",
    text: "Перед ответом ассистент смотрит ваши товары, цены, остатки и документы. Он отвечает на том языке, на котором пишет клиент.",
    points: ["Никогда не называет цену, которую вы не задали", "Предлагает замену, если товара нет в наличии", "Опирается на ваши прайс-листы, FAQ и правила"],
    prompt: "Выберите вопрос, который мог бы задать клиент:",
  },
  demo: {
    chips: [
      { q: "Какой у вас график работы?", a: "Мы работаем с понедельника по субботу, с 9:00 до 19:00, в воскресенье выходной. Заказать здесь можно в любое время 😊" },
      { q: "Сколько стоит кожаная сумка?", a: "Кожаная сумка стоит 3 800 ₽, но сейчас её нет в наличии. Хотите платье из вакса (2 300 ₽) или сообщить вам, когда сумка появится?" },
      { q: "Можно оплатить при получении?", a: "Да: можно оплатить наличными или переводом при получении. Если хотите, сразу подготовлю счёт." },
      { q: "Хочу поговорить с человеком", a: "Конечно, сотрудник нашей команды скоро вам ответит.", handoff: true },
    ],
    handoff: "Передано Мусе. Ассистент больше не отвечает.",
    again: "Попробуйте другой вопрос",
  },
  billing: {
    kicker: "Продавать",
    title: "Счёт уходит прямо в переписку",
    text: "Счета на продажу, закупки и платежи в одном месте. Остатки уменьшаются при продаже и растут при закупке, без таблиц.",
    points: ["Отправка счёта в WhatsApp в один клик", "Настраиваемые налоги и 162 валюты", "Долги клиентов и маржа с первого взгляда"],
    stockTitle: "Склад",
    stock: [["Платье из вакса (M)", "4"], ["Кожаная сумка", "0"], ["Ткань вакс, 6 ярдов", "12"]],
    out: "Нет в наличии",
  },
  team: {
    kicker: "Передать",
    title: "Команда подключается, когда это важно",
    text: "Все диалоги попадают в общие входящие. Если клиент просит человека или недоволен, ассистент отходит в сторону и отвечает сотрудник.",
    points: ["ИИ-агенты и люди в одних входящих", "Ответивший сотрудник назначается автоматически", "Верните диалог ассистенту, когда закончите"],
    inboxTitle: "Входящие",
    inbox: [
      { name: "Фату", preview: "Вы доставляете по воскресеньям?", human: false },
      { name: "Ибрагим", preview: "Хочу поговорить с человеком", human: true },
      { name: "Клара", preview: "Счёт получила, спасибо!", human: false },
    ],
    ai: "Ассистент",
    human: "Муса",
  },
  more: {
    title: "А ещё в Wasell",
    items: [
      { title: "Документы", text: "Загрузите файлы PDF, Word или Excel. Ассистент использует их в ответах." },
      { title: "Рассылки", text: "Одобренные шаблоны WhatsApp для контактов по тегам с отчётами о доставке и прочтении." },
      { title: "Отчёты", text: "Продажи, лидеры продаж, долги клиентов. Спросите панель: «Сколько я продал сегодня?»" },
    ],
  },
  steps: {
    kicker: "Как начать",
    title: "Три шага, без программиста",
    items: [
      { title: "Создайте аккаунт", text: "Название бизнеса, валюта и язык. Для старта — 100 кредитов в подарок." },
      { title: "Добавьте то, что продаёте", text: "Товары с ценами и остатками, а также документы, если они есть." },
      { title: "Поделитесь ссылкой", text: "Ссылка WhatsApp и QR-код готовы сразу. Разместите их на странице, пакетах, у кассы." },
    ],
  },
  numbers: {
    kicker: "Ваш номер WhatsApp",
    title: "Начните на нашем номере, перейдите на свой, когда будете готовы",
    shared: {
      badge: "Сразу",
      title: "Общий номер Wasell",
      text: "Никаких настроек. Клиенты находят вас по вашей ссылке или QR-коду, а ассистент представляет ваш бизнес.",
      points: ["Работает сразу после регистрации", "Ваша ссылка и QR-код", "Ничего не нужно устанавливать"],
    },
    own: {
      badge: "Когда вырастете",
      title: "Собственный номер",
      text: "Подключите его в один клик через аккаунт Facebook. Клиенты видят название вашей компании.",
      points: ["Ваше имя и ваш номер", "Рассылки", "Можно оставить в приложении WhatsApp Business"],
    },
  },
  world: {
    kicker: "Любой язык, любая валюта",
    title: "Клиент пишет по-испански? Ответ будет по-испански.",
    text: "Ассистент отвечает на языке клиента. Цены и счета работают в 162 валютах, а панель может показывать суммы по курсу дня.",
    chips: ["Français", "English", "Español", "Русский", "Português", "Kiswahili", "العربية", "Deutsch"],
    chipsNote: "Панель доступна на французском, английском, испанском и русском. Ассистент отвечает на языке каждого клиента.",
  },
  pricing: {
    kicker: "Кредиты",
    title: "Вы платите за то, что делает ассистент",
    subtitle: "Никакой платы за подключение. Кредит тратится, когда ИИ работает на вас.",
    free: "100 кредитов",
    freeLabel: "в подарок при регистрации",
    points: [
      "1 кредит = 1 ответ ИИ в WhatsApp",
      "Ответы вашей команды бесплатны",
      "Счета, склад, входящие и отчёты включены",
      "1 кредит за сообщение рассылки",
      "Пополняйте, когда нужно",
    ],
    cta: "Получить 100 кредитов",
  },
  faq: {
    title: "Что нас часто спрашивают",
    items: [
      { q: "Нужен ли номер WhatsApp Business?", a: "Нет. Вы начинаете на общем номере Wasell со своей ссылкой и QR-кодом. Когда будете готовы, подключите свой номер в один клик." },
      { q: "Можно продолжать пользоваться приложением WhatsApp Business?", a: "Да. При подключении номера отметьте вариант для приложения WhatsApp Business: вы продолжите им пользоваться, а ассистент будет отвечать параллельно (при соблюдении условий Meta)." },
      { q: "Может ли ИИ придумать цену?", a: "Он использует только ваш каталог, остатки и документы. Если чего-то не знает, говорит об этом и предлагает связать клиента с командой." },
      { q: "А если клиент хочет поговорить с человеком?", a: "Диалог передаётся команде во входящие, ИИ перестаёт отвечать, а ответивший сотрудник назначается автоматически." },
      { q: "Какие языки и валюты?", a: "Ассистент отвечает на языке клиента. Панель доступна на французском, английском, испанском и русском, а суммы — в 162 валютах." },
      { q: "Мои данные хранятся отдельно?", a: "У каждой компании своё пространство: клиенты, документы и диалоги никогда не передаются другим компаниям." },
    ],
  },
  cta: { title: "Откройте свой магазин в WhatsApp уже сегодня", text: "Создайте аккаунт, добавьте несколько товаров и поделитесь ссылкой.", button: "Создать аккаунт" },
  footer: {
    tagline: "Счета, склад и ИИ-ассистент для вашего бизнеса в WhatsApp.",
    rights: "Все права защищены.",
    credits: "Фото",
  },
};

export const LANDING: Record<Locale, LandingDict> = { en, fr, es, ru };
