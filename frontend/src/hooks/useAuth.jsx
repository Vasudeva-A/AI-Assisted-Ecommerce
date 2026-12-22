import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { accountApi } from "../api/accountApi";
import { authApi } from "../api/authApi";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [googleOAuthEnabled, setGoogleOAuthEnabled] = useState(false);
  const [googleOAuthStartUrl, setGoogleOAuthStartUrl] = useState("");

  const loadSession = useCallback(async () => {
    try {
      const [profileRes, configRes] = await Promise.allSettled([
        accountApi.getProfile(),
        authApi.getConfig(),
      ]);
      if (profileRes.status === "fulfilled") {
        setUser(profileRes.value.user);
      } else {
        setUser(null);
      }
      if (configRes.status === "fulfilled") {
        setGoogleOAuthEnabled(Boolean(configRes.value.googleOAuthEnabled));
        setGoogleOAuthStartUrl(configRes.value.googleOAuthStartUrl || "");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  const register = async (data) => {
    const res = await authApi.register(data);
    setUser(res.user);
    return res;
  };

  const login = async (data) => {
    const res = await authApi.login(data);
    setUser(res.user);
    return res;
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
    }
  };

  const refreshProfile = useCallback(async () => {
    const res = await accountApi.getProfile();
    setUser(res.user);
    return res.user;
  }, []);

  const value = {
    user,
    setUser,
    loading,
    googleOAuthEnabled,
    googleOAuthStartUrl,
    register,
    login,
    logout,
    refreshProfile,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
