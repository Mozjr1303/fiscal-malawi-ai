import React, { createContext, useContext, useState, useEffect } from 'react';
import { User } from '../../types';
import { api } from '../../services/api';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string, role?: string) => Promise<void>;
  logout: () => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('fiscalguard_token');
    const storedUser = localStorage.getItem('fiscalguard_user');

    if (!token) {
      localStorage.removeItem('fiscalguard_user');
      setUser(null);
      setLoading(false);
      return;
    }

    if (storedUser) {
      try {
        setUser(JSON.parse(storedUser));
      } catch {
        localStorage.removeItem('fiscalguard_token');
        localStorage.removeItem('fiscalguard_user');
      }
    }

    // Validate existing token against backend
    api.getCurrentUser()
      .then((u) => {
        setUser(u);
        localStorage.setItem('fiscalguard_user', JSON.stringify(u));
      })
      .catch(() => {
        localStorage.removeItem('fiscalguard_token');
        localStorage.removeItem('fiscalguard_user');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    localStorage.setItem('fiscalguard_token', res.access_token);
    localStorage.setItem('fiscalguard_user', JSON.stringify(res.user));
    setUser(res.user);
  };

  const register = async (fullName: string, email: string, password: string, role?: string) => {
    const res = await api.register({ full_name: fullName, email, password, role });
    localStorage.setItem('fiscalguard_token', res.access_token);
    localStorage.setItem('fiscalguard_user', JSON.stringify(res.user));
    setUser(res.user);
  };

  const logout = () => {
    api.logout().catch(() => {});
    localStorage.removeItem('fiscalguard_token');
    localStorage.removeItem('fiscalguard_user');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within an AuthProvider');
  return context;
};
