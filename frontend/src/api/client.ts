import axios from "axios";

// Vite dev server의 /api 프록시를 경유하므로 baseURL은 상대 경로.
// 프로덕션은 FastAPI가 정적 파일과 API를 동일 origin에서 서빙하므로 그대로 동작.
export const http = axios.create({
  baseURL: "/",
  timeout: 120_000,
  headers: { "Content-Type": "application/json" },
});
