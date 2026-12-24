import api from "./api";

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  is_active: boolean;
}

interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export const authService = {
  async login(email: string, password: string): Promise<AuthUser> {
    const response = await api.post<TokenResponse>("/auth/login", {
      email,
      password
    });
    localStorage.setItem("access_token", response.data.access_token);
    return response.data.user;
  },

  async register(fullName: string, email: string, password: string): Promise<void> {
    await api.post<AuthUser>("/auth/register", {
      full_name: fullName,
      email,
      password
    });
  },

  logout(): void {
    localStorage.removeItem("access_token");
  }
};
