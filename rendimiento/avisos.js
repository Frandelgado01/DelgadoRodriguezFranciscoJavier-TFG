// Rendimiento de POST /avisos/comprobar (T-231 de la 008; SC-805; R12 de la 001 y constitución).
//
// 20 usuarios virtuales durante 2 minutos, cada uno con la sesión de una explotación distinta, comprueban borradores
// con el doble de la dosis máxima. Los umbrales son los de la constitución: si no se cumplen, k6 termina con error.
// R12 no fija la pausa entre peticiones: es de 1 s y se puede cambiar con PAUSA (0 mide sin pausa).
import http from "k6/http";
import { check, sleep } from "k6";

const sesiones = JSON.parse(open("./sesiones.json"));
const URL_API = __ENV.URL_API || "http://api-k6:8000/api";
const PAUSA = Number(__ENV.PAUSA || 1);

export const options = {
  vus: 20,
  duration: "2m",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300"],
    checks: ["rate==1"],
  },
  summaryTrendStats: ["min", "med", "avg", "p(90)", "p(95)", "p(99)", "max"],
};

export default function () {
  const { token, borradores } = sesiones[(__VU - 1) % sesiones.length];
  // La cookie es Secure y aquí se habla con la API sin Caddy: se envía a mano.
  const respuesta = http.post(`${URL_API}/avisos/comprobar`, JSON.stringify(borradores[__ITER % borradores.length]), {
    headers: { "Content-Type": "application/json", Cookie: `__Host-sesion=${token}` },
  });
  check(respuesta, {
    "responde 200": (r) => r.status === 200,
    "avisa de la dosis": (r) => r.status === 200 && r.json("avisos").some((a) => a.tipo === "dosis_superior"),
  });
  sleep(PAUSA);
}
