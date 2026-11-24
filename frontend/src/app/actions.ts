"use server";

import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/api";
import { clearSession, setSession } from "@/lib/session";

// `values` returns the submitted fields (without the password) because React 19
// resets the form after an action finishes; without it the email vanishes on every failure.
export type FormState = { error?: string; values?: Record<string, string> };

const SERVER_DOWN = "Server tidak dapat dihubungi. Coba lagi sebentar lagi.";

function field(formData: FormData, key: string): string {
  return String(formData.get(key) ?? "").trim();
}

async function post(path: string, json: unknown): Promise<Response | null> {
  try {
    return await backendFetch(path, { method: "POST", json });
  } catch {
    return null;
  }
}

// Store the token from the login/signup response in the cookie, then go to the dashboard.
async function startSession(res: Response): Promise<never> {
  await setSession((await res.json()).access_token);
  redirect("/dashboard");
}

export async function login(_prev: FormState, formData: FormData): Promise<FormState> {
  const email = field(formData, "email");
  const password = String(formData.get("password") ?? "");
  const values = { email };
  if (!email || !password) return { error: "Email dan password wajib diisi.", values };

  const res = await post("/auth/login", { email, password });
  if (!res) return { error: SERVER_DOWN, values };
  if (res.status === 401) return { error: "Email atau password salah.", values };
  if (res.status === 422) return { error: "Format email tidak valid.", values };
  if (!res.ok) return { error: "Terjadi kesalahan. Coba lagi.", values };

  return startSession(res);
}

export async function signup(_prev: FormState, formData: FormData): Promise<FormState> {
  const business_name = field(formData, "business_name");
  const full_name = field(formData, "full_name");
  const email = field(formData, "email");
  const password = String(formData.get("password") ?? "");
  const values = { business_name, full_name, email };
  if (!business_name || !full_name || !email || !password) {
    return { error: "Semua kolom wajib diisi.", values };
  }
  if (password.length < 8) return { error: "Password minimal 8 karakter.", values };

  const res = await post("/auth/signup", { business_name, full_name, email, password });
  if (!res) return { error: SERVER_DOWN, values };
  if (res.status === 409) return { error: "Email sudah terdaftar.", values };
  if (res.status === 422) {
    return { error: "Periksa kembali isian Anda (format email, panjang nama).", values };
  }
  if (!res.ok) return { error: "Terjadi kesalahan. Coba lagi.", values };

  return startSession(res);
}

export async function logout() {
  await clearSession();
  redirect("/login");
}
