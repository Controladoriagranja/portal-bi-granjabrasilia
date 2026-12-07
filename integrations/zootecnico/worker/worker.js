const PORTAL_ORIGIN =
  "https://controladoriagranja.github.io";

const PORTAL_AUTH_ME =
  "https://portal-bi-granjabrasilia.onrender.com/api/auth/me";

const INTERNAL_API =
  "http://192.168.1.193:8010";


function corsHeaders(origin) {
  const headers = new Headers();

  if (origin === PORTAL_ORIGIN) {
    headers.set(
      "Access-Control-Allow-Origin",
      PORTAL_ORIGIN
    );

    headers.set(
      "Access-Control-Allow-Headers",
      "Authorization, Content-Type, Accept"
    );

    headers.set(
      "Access-Control-Allow-Methods",
      "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    );

  }

  headers.set("Vary", "Origin, Authorization");
  headers.set("Cache-Control", "no-store");

  return headers;
}


function json(data, status, origin) {
  const headers = corsHeaders(origin);

  headers.set(
    "Content-Type",
    "application/json; charset=utf-8"
  );

  headers.set("Cache-Control", "no-store");

  return new Response(
    JSON.stringify(data),
    {
      status,
      headers
    }
  );
}


function basicAuth(user, password) {
  const bytes =
    new TextEncoder().encode(
      `${user}:${password}`
    );

  let binary = "";

  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }

  return btoa(binary);
}


// Fábrica: exceção individual enviada pela CENTRAL, nunca por parâmetros do cliente.
const FACTORY_PAGES = ["consumo-racao", "custo-producao", "producao-formula", "diario-fabrica"];
const FACTORY_ACCESS_PATH = "/api/portal/fabrica_racao/acesso";
const FACTORY_SAFE_PATHS = new Set([
  "/api/portal/fabrica_racao/dados/consumo_medio_racao",
  "/api/portal/fabrica_racao/dados/metas",
  "/api/portal/fabrica_racao/dados/producao_formula_contexto_bi",
  "/api/portal/fabrica_racao/dados/producao_formula_realizado_bi",
  "/api/portal/fabrica_racao/diario"
]);
const FACTORY_COST_SOURCES = ["custo_producao_mensal", "movimentacao_materiais", "gastos_detalhes", "gastos_conferencia", "frete_detalhes", "frete_conferencia"];
function factoryResource(url) {
  let path;
  try { path = decodeURIComponent(url.pathname).replace(/\/+$/, ""); } catch (_) { return {related: true, path: ""}; }
  const source = /(^|\/)(fabrica_racao|fabrica_de_racao|fabrica-racao|fabrica-de-racao)(\/|$)/i;
  const related = source.test(path) || FACTORY_COST_SOURCES.some(name => path.toLowerCase().includes(name)) ||
    [...url.searchParams.values()].some(value => /fabrica[_-](de[_-])?racao/i.test(value) || FACTORY_COST_SOURCES.some(name => value.toLowerCase().includes(name)));
  return {related, path};
}
function validFactoryPolicy(policy) {
  if (policy?.policyVersion !== 1 || typeof policy.costProductionAllowed !== "boolean" || !Array.isArray(policy.pageIds)) return false;
  const expected = FACTORY_PAGES.filter(page => page !== "custo-producao" || policy.costProductionAllowed);
  return expected.length === policy.pageIds.length && expected.every(page => policy.pageIds.includes(page));
}
async function factoryBodyResource(request) {
  if (!request.body || !request.headers.get('Content-Type')?.toLowerCase().startsWith('application/json')) return false;
  const reader = request.clone().body.getReader();
  const chunks = []; let size = 0;
  while (true) {
    const {done,value} = await reader.read(); if (done) break;
    size += value.byteLength;
    if (size > 65536) { reader.cancel().catch(() => {}); throw new Error('Consulta JSON acima do limite seguro de validação.'); }
    chunks.push(value);
  }
  const bytes = new Uint8Array(size); let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk,offset); offset += chunk.byteLength; }
  const data = JSON.parse(new TextDecoder().decode(bytes));
  function related(value,depth=0) {
    if (depth > 20) throw new Error('Consulta JSON inválida.');
    if (typeof value === 'string') return /fabrica[_-](de[_-])?racao/i.test(value) || FACTORY_COST_SOURCES.some(name => value.toLowerCase().includes(name));
    if (value && typeof value === 'object') return Object.values(value).some(item => related(item,depth+1));
    return false;
  }
  return related(data);
}
function allowedFactoryRequest(url, path, method, policy) {
  if (policy.costProductionAllowed) return true;
  if (!['GET','HEAD'].includes(method) || !FACTORY_SAFE_PATHS.has(path)) return false;
  // Impede selecionar outra fonte por parâmetros de uma rota genérica.
  return ![...url.searchParams.keys()].some(key => /^(schema|esquema|table|tabela|view|fonte|sql|query|relatorio|endpoint)$/i.test(key));
}

export default {
  async fetch(request, env) {

    const url = new URL(request.url);

    const origin =
      request.headers.get("Origin");


    // --------------------------------
    // CORS
    // --------------------------------

    if (request.method === "OPTIONS") {

      if (origin !== PORTAL_ORIGIN) {
        return new Response(null, {
          status: 403,
          headers: {"Cache-Control": "no-store", "Vary": "Origin"}
        });
      }

      return new Response(null, {
        status: 204,
        headers: corsHeaders(origin)
      });
    }


    // Navegadores de outros sites
    if (
      origin &&
      origin !== PORTAL_ORIGIN
    ) {
      return json(
        {
          detail: "Origem não autorizada"
        },
        403,
        origin
      );
    }


    // --------------------------------
    // SOMENTE /api/*
    // --------------------------------

    if (!url.pathname.startsWith("/api/")) {
      return json(
        {
          detail: "Not Found"
        },
        404,
        origin
      );
    }

    if ([...url.searchParams.keys()].some(key => /^(authorization|access_token|token|x-portal-authorization)$/i.test(key))) {
      return json({detail: "Credenciais não são aceitas na URL"}, 400, origin);
    }


    // --------------------------------
    // TOKEN DO PORTAL
    // --------------------------------

    const authorization =
      request.headers.get("Authorization") || "";


    if (
      !authorization.startsWith("Bearer ") || authorization.length > 4096 || !authorization.slice(7).trim()
    ) {
      return json(
        {
          detail: "Não autenticado"
        },
        401,
        origin
      );
    }


    // --------------------------------
    // VALIDA TOKEN NO RENDER
    // --------------------------------

    let authResponse;

    try {

      authResponse = await fetch(
        PORTAL_AUTH_ME,
        {
          method: "GET",

          cache: "no-store",
          redirect: "manual",
          headers: {
            "Accept": "application/json",
            "Cache-Control": "no-store",
            "Authorization": authorization
          }
        }
      );

    } catch (error) {

      return json(
        {
          detail:
            "Não foi possível validar a sessão."
        },
        503,
        origin
      );
    }


    if (authResponse.status === 401 || authResponse.status === 403) {
      return json(
        {
          detail:
            "Sessão inválida ou expirada"
        },
        authResponse.status,
        origin
      );
    }


    if (!authResponse.ok) {
      return json(
        {
          detail:
            "Serviço de autenticação indisponível",
          status: authResponse.status
        },
        503,
        origin
      );
    }


    let authData;
    try {
      authData = await authResponse.json();
    } catch (_) {
      return json({ detail: "Resposta de autenticação inválida" }, 503, origin);
    }


    if (
      !authData?.ok ||
      !authData?.user?.email ||
      !Number.isSafeInteger(authData?.user?.id) ||
      authData.user.id < 1 ||
      authData.user.ativo !== true
    ) {
      return json(
        {
          detail: "Usuário não autorizado"
        },
        401,
        origin
      );
    }


    // --------------------------------
    // CREDENCIAL DA API INTERNA
    // --------------------------------

    const factory = factoryResource(url);
    if (authData.user.factoryAccess?.costProductionAllowed === false) {
      try { factory.related = factory.related || await factoryBodyResource(request); }
      catch (_) { return json({detail:"Não foi possível validar a origem da consulta."},403,origin); }
    }
    if (factory.related) {
      const policy = authData.user.factoryAccess;
      if (authData.user.userManagementOnly) return json({detail:"Sem acesso aos relatórios."},403,origin);
      if (!validFactoryPolicy(policy)) return json({detail:"Permissões da Fábrica indisponíveis. Atualize o backend da CENTRAL."},503,origin);
      if (factory.path === FACTORY_ACCESS_PATH) {
        if (request.method !== 'GET') return json({detail:"Método não permitido"},405,origin);
        return json({ok:true,...policy},200,origin);
      }
      if (!allowedFactoryRequest(url, factory.path, request.method, policy)) {
        return json({detail:"Você não possui acesso a Custo Produção ou aos seus detalhamentos."},403,origin);
      }
    }

    if (
      !env.API_USER ||
      !env.API_PASSWORD
    ) {
      return json(
        {
          detail:
            "Credenciais internas não configuradas"
        },
        500,
        origin
      );
    }


    const headers =
      new Headers(request.headers);

    // Sobrescrever qualquer identidade enviada pelo cliente com o Bearer validado.
    // Basic autentica a infraestrutura; o Bearer autoriza o usuário na API.
    headers.set("X-Portal-Authorization", authorization);
    headers.set("Cache-Control", "no-store");


    headers.set(
      "Authorization",
      "Basic " +
      basicAuth(
        env.API_USER,
        env.API_PASSWORD
      )
    );


    // Não encaminha informações
    // desnecessárias do navegador.
    headers.delete("Origin");
    headers.delete("Referer");
    headers.delete("Cookie");


    // --------------------------------
    // URL DA API INTERNA
    // --------------------------------

    const targetUrl =
      new URL(
        url.pathname + url.search,
        INTERNAL_API
      );


    const proxyRequest =
      new Request(
        targetUrl.toString(),
        {
          method: request.method,
          cache: "no-store",
          headers: headers,

          body:
            request.method === "GET" ||
            request.method === "HEAD"
              ? undefined
              : request.body,

          redirect: "manual"
        }
      );


    // ========================================
    // IMPORTANTE:
    // VPC BINDING, NÃO fetch() NORMAL
    // ========================================

    let upstream;

    try {

      upstream =
        await env.PRIVATE_API.fetch(
          proxyRequest
        );

    } catch (error) {

      return json(
        {
          detail:
            "API interna indisponível"
        },
        502,
        origin
      );
    }

    if (upstream.status >= 300 && upstream.status < 400) {
      return json({ detail: "Redirecionamento inesperado da API interna" }, 502, origin);
    }
    if (upstream.status >= 500) {
      return json({ detail: "Serviço de dados temporariamente indisponível" }, upstream.status, origin);
    }


    // --------------------------------
    // RETORNO
    // --------------------------------

    const responseHeaders =
      new Headers(upstream.headers);


    responseHeaders.delete(
      "WWW-Authenticate"
    );
    responseHeaders.delete("Authorization");
    responseHeaders.delete("X-Portal-Authorization");
    responseHeaders.delete("Set-Cookie");
    // Metadado de apresentação; a autorização continua obrigatória na API.
    const exposed = new Set((responseHeaders.get("Access-Control-Expose-Headers") || "").split(",").map(x => x.trim()).filter(Boolean));
    exposed.add("X-Zootecnico-Status-Acerto");
    responseHeaders.set("Access-Control-Expose-Headers", [...exposed].join(", "));
    responseHeaders.delete("Access-Control-Allow-Origin");
    responseHeaders.delete("Access-Control-Allow-Credentials");

    const vary = new Set((responseHeaders.get("Vary") || "").split(",").map(x => x.trim()).filter(Boolean));


    const cors =
      corsHeaders(origin);


    for (
      const [key, value]
      of cors.entries()
    ) {
      if (key.toLowerCase() === "vary") continue;
      responseHeaders.set(
        key,
        value
      );
    }
    for (const key of ["Origin", "Authorization", "X-Portal-Authorization"]) vary.add(key);
    responseHeaders.set("Vary", [...vary].join(", "));


    responseHeaders.set(
      "Cache-Control",
      "no-store"
    );


    return new Response(
      upstream.body,
      {
        status: upstream.status,
        headers: responseHeaders
      }
    );
  }
};
