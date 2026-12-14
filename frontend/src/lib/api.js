import axios from "axios";

// Puxa a URL perfeitamente do seu .env
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

// Mantém a estrutura original do seu projeto que usa o sufixo /api
const BASE_URL = `${BACKEND_URL}/api`;

// 1. Exporta o API maiúsculo (Para agradar os arquivos antigos do projeto)
export const API = axios.create({
  baseURL: BASE_URL,
  withCredentials: true,
});

// 2. Exporta o api minúsculo (Para agradar a nossa nova tela Patients.jsx)
export const api = API;

// Autenticação real: cookie de sessão HttpOnly (withCredentials) ou Bearer
// token salvo no login. Nenhum usuário mock é injetado.

export default API;
export const BACKEND_URL_EXPORT = BACKEND_URL;

// Login Google: fluxo OAuth próprio no backend (authorization code + PKCE).
// `next` é um caminho relativo interno validado server-side.
export const googleLoginUrl = (next = "/dashboard") =>
  `${BACKEND_URL}/api/auth/google/start?next=${encodeURIComponent(next)}`;
