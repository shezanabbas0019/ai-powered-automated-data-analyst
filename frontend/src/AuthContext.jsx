import React, {
  createContext,
  useContext,
  useState
} from "react";

const AuthContext = createContext(null);

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export function AuthProvider({ children }) {

  const [token, setToken] = useState(null);
  const [user, setUser] = useState(null);

  async function authenticate(endpoint, details) {

    const response = await fetch(
      `${API}/auth/${endpoint}`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(details)
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : "Please check your details."
      );
    }

    setToken(data.access_token);
    setUser(data.user);
  }

  function login(email, password) {
    return authenticate("login", {
      email,
      password
    });
  }

  function register(name, email, password) {
    return authenticate("register", {
      name,
      email,
      password
    });
  }

  function logout() {
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        login,
        register,
        logout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}