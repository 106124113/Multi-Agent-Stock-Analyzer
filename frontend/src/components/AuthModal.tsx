import React, { useEffect, useRef, useState } from 'react';
import { X, Lock, Mail, User as UserIcon, Eye, EyeOff, AlertCircle, Loader2, ShieldCheck, ArrowLeft } from 'lucide-react';
import { loginUser, registerUser, googleAuth, verifyEmailCode, resendVerificationCode, fetchAuthConfig, ApiError } from '../api';
import type { User } from '../types';
import logoImg from '../assets/logo.png';

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              theme?: 'outline' | 'filled_blue' | 'filled_black';
              size?: 'large' | 'medium' | 'small';
              shape?: 'rectangular' | 'pill' | 'circle' | 'square';
              width?: number | string;
              text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
            }
          ) => void;
        };
      };
    };
  }
}

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAuthSuccess: (user: User) => void;
  initialMode?: 'signin' | 'signup';
  actionPrompt?: string | null;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  isOpen,
  onClose,
  onAuthSuccess,
  initialMode = 'signin',
  actionPrompt = null,
}) => {
  const [mode, setMode] = useState<'signin' | 'signup' | 'verify'>(initialMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  const [googleClientId, setGoogleClientId] = useState<string | null>(
    (import.meta as any).env?.VITE_GOOGLE_CLIENT_ID || null
  );
  const googleButtonRef = useRef<HTMLDivElement>(null);
  const onAuthSuccessRef = useRef(onAuthSuccess);
  const onCloseRef = useRef(onClose);
  onAuthSuccessRef.current = onAuthSuccess;
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!isOpen) return;
    fetchAuthConfig()
      .then((cfg) => {
        if (cfg?.google_client_id) {
          setGoogleClientId((prev) =>
            prev === cfg.google_client_id ? prev : cfg.google_client_id
          );
        }
      })
      .catch(() => {});
  }, [isOpen]);

  const isVerifyMode = mode === 'verify';

  useEffect(() => {
    if (!isOpen || isVerifyMode || !googleClientId || !googleButtonRef.current) return;

    const initGoogleButton = () => {
      const gis = window.google?.accounts?.id;
      if (!gis || !googleButtonRef.current) return false;

      googleButtonRef.current.innerHTML = '';
      gis.initialize({
        client_id: googleClientId,
        callback: async (response: { credential?: string }) => {
          if (!response?.credential) {
            setError('Google Sign-In did not return a valid credential.');
            return;
          }
          setError(null);
          setIsGoogleLoading(true);
          try {
            const res = await googleAuth(response.credential);
            onAuthSuccessRef.current(res.user);
            onCloseRef.current();
          } catch (err: any) {
            setError(err.message || 'Google authentication failed.');
          } finally {
            setIsGoogleLoading(false);
          }
        },
      });
      const containerWidth = googleButtonRef.current.parentElement?.clientWidth || 320;
      const btnWidth = Math.max(220, Math.min(360, containerWidth));
      gis.renderButton(googleButtonRef.current, {
        theme: 'outline',
        size: 'large',
        shape: 'pill',
        width: btnWidth,
        text: 'continue_with',
      });
      return true;
    };

    if (!initGoogleButton()) {
      const timer = setInterval(() => {
        if (initGoogleButton()) {
          clearInterval(timer);
        }
      }, 250);
      return () => clearInterval(timer);
    }
  }, [isOpen, isVerifyMode, googleClientId]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfoMessage(null);
    setIsLoading(true);

    try {
      if (mode === 'signup') {
        if (!name.trim()) {
          throw new Error('Please enter your full name');
        }
        if (password.length < 6) {
          throw new Error('Password must be at least 6 characters');
        }
        const res = await registerUser(name.trim(), email.trim(), password);
        setInfoMessage(res.message);
        setOtpCode('');
        setMode('verify');
      } else if (mode === 'verify') {
        const cleanCode = otpCode.trim();
        if (cleanCode.length !== 6) {
          throw new Error('Please enter the 6-digit verification code.');
        }
        const res = await verifyEmailCode(email.trim(), cleanCode);
        onAuthSuccess(res.user);
        onClose();
      } else {
        const res = await loginUser(email.trim(), password);
        onAuthSuccess(res.user);
        onClose();
      }
    } catch (err: any) {
      if (err instanceof ApiError && err.status === 403 && mode === 'signin') {
        setError(err.message);
        setInfoMessage('Enter your 6-digit code below or click Resend Code.');
        setMode('verify');
      } else {
        setError(err.message || 'Authentication failed. Please verify your credentials.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleResendCode = async () => {
    setError(null);
    setInfoMessage(null);
    setIsLoading(true);
    try {
      const res = await resendVerificationCode(email.trim());
      setInfoMessage(res.message);
    } catch (err: any) {
      setError(err.message || 'Could not resend verification code.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 dark:bg-black/80 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-md overflow-hidden rounded-3xl border border-[#dee1e6] dark:border-white/10 bg-white dark:bg-[#16181c] p-6 sm:p-8 shadow-2xl backdrop-blur-2xl transition-all">
        {/* Close Button */}
        <button
          onClick={onClose}
          type="button"
          className="absolute top-5 right-5 rounded-full p-1.5 text-[#7c828a] hover:bg-black/5 dark:hover:bg-white/10 hover:text-[#0a0b0d] dark:hover:text-white transition-all cursor-pointer"
        >
          <X className="h-5 w-5" />
        </button>

        {/* Header */}
        <div className="mb-6 text-center">
          <img
            src={logoImg}
            alt="EquiAgentic Logo"
            className="w-14 h-14 rounded-2xl object-contain bg-white dark:bg-white/5 mx-auto mb-3 border border-[#dee1e6] dark:border-white/10 p-1.5 shadow-sm"
          />
          <h2 className="text-xl font-normal tracking-tight text-[#0a0b0d] dark:text-white font-display">
            {mode === 'verify'
              ? 'Verify Your Email'
              : actionPrompt
                ? 'Authentication Required'
                : mode === 'signin'
                  ? 'Sign in to EquiAgentic'
                  : 'Create Investor Account'}
          </h2>
          <p className="mt-1 text-xs text-[#5b616e] dark:text-[#a8acb3] font-sans">
            {mode === 'verify'
              ? `Enter the 6-digit verification code sent to ${email}`
              : actionPrompt || 'Access multi-agent deliberations & persistent report history'}
          </p>
        </div>

        {/* Info Alert */}
        {infoMessage && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-[#05b169]/30 bg-[#05b169]/10 p-3 text-xs text-[#05b169]">
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#05b169]" />
            <span>{infoMessage}</span>
          </div>
        )}

        {/* Error Alert */}
        {error && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-[#cf202f]/30 bg-[#cf202f]/10 p-3 text-xs text-[#cf202f]">
            <AlertCircle className="h-4 w-4 shrink-0 text-[#cf202f]" />
            <span>{error}</span>
          </div>
        )}

        {mode !== 'verify' && (
          <>
            {/* Real Google Identity Services Button */}
            <div className="flex flex-col items-center">
              {googleClientId ? (
                <div className="relative w-full max-w-[360px] min-h-[44px] rounded-full overflow-hidden flex items-center justify-center">
                  <div
                    ref={googleButtonRef}
                    style={{ colorScheme: 'light' }}
                    className="w-full min-h-[44px] flex items-center justify-center bg-white"
                  />
                  {isGoogleLoading && (
                    <div className="absolute inset-0 rounded-full bg-[#f7f7f7] dark:bg-[#23262d] border border-[#dee1e6] dark:border-white/10 flex items-center justify-center gap-2 text-xs font-medium text-[#5b616e] dark:text-[#a8acb3]">
                      <Loader2 className="w-4 h-4 animate-spin" />
                    </div>
                  )}
                </div>
              ) : (
                <button
                  type="button"
                  disabled
                  title="Set GOOGLE_CLIENT_ID in backend/.env to enable Google Sign-In"
                  className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-full border border-[#dee1e6] dark:border-white/10 bg-[#f7f7f7] dark:bg-white/5 text-[#7c828a] text-xs font-medium opacity-70 cursor-not-allowed"
                >
                  <span>Google Sign-In not configured (missing GOOGLE_CLIENT_ID)</span>
                </button>
              )}
            </div>

            {/* Divider */}
            <div className="relative my-5 flex items-center justify-center">
              <div className="w-full border-t border-[#dee1e6] dark:border-white/10" />
              <span className="absolute bg-white dark:bg-[#16181c] px-3 text-[10px] uppercase font-mono tracking-wider text-[#7c828a]">
                or continue with email
              </span>
            </div>

            {/* Mode Switcher Tabs */}
            <div className="flex rounded-full bg-[#f7f7f7] dark:bg-white/5 p-1 border border-[#dee1e6] dark:border-white/10 mb-4">
              <button
                type="button"
                onClick={() => { setMode('signin'); setError(null); setInfoMessage(null); }}
                className={`flex-1 py-1.5 text-xs font-semibold rounded-full transition-all cursor-pointer ${
                  mode === 'signin'
                    ? 'bg-white dark:bg-white/15 text-[#0a0b0d] dark:text-white shadow-sm'
                    : 'text-[#7c828a] hover:text-[#0a0b0d] dark:hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode('signup'); setError(null); setInfoMessage(null); }}
                className={`flex-1 py-1.5 text-xs font-semibold rounded-full transition-all cursor-pointer ${
                  mode === 'signup'
                    ? 'bg-white dark:bg-white/15 text-[#0a0b0d] dark:text-white shadow-sm'
                    : 'text-[#7c828a] hover:text-[#0a0b0d] dark:hover:text-white'
                }`}
              >
                Create Account
              </button>
            </div>
          </>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === 'verify' ? (
            <>
              <div>
                <label className="block text-[11px] font-mono text-[#5b616e] dark:text-[#a8acb3] uppercase tracking-wider mb-1.5 font-semibold">
                  6-Digit Verification Code
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  placeholder="123456"
                  className="w-full text-center tracking-[0.4em] text-lg font-mono rounded-xl border border-[#dee1e6] dark:border-white/10 bg-[#f7f7f7] dark:bg-[#0a0b0d] px-4 py-3 text-[#0a0b0d] dark:text-white placeholder-[#7c828a] focus:border-[#0052ff] focus:outline-none focus:ring-1 focus:ring-[#0052ff] transition-all"
                />
              </div>

              <button
                type="submit"
                disabled={isLoading || otpCode.length !== 6}
                className="cb-pill-btn-primary w-full py-3 text-xs font-semibold shadow-sm cursor-pointer disabled:opacity-50"
              >
                {isLoading ? (
                  <span className="flex items-center justify-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Verifying...</span>
                  </span>
                ) : (
                  <span>Verify &amp; Sign In</span>
                )}
              </button>

              <div className="flex items-center justify-between pt-2 text-xs">
                <button
                  type="button"
                  onClick={() => { setMode('signin'); setError(null); setInfoMessage(null); }}
                  className="inline-flex items-center gap-1 text-[#7c828a] hover:text-[#0a0b0d] dark:hover:text-white cursor-pointer"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  <span>Back to Sign In</span>
                </button>
                <button
                  type="button"
                  disabled={isLoading}
                  onClick={handleResendCode}
                  className="text-[#0052ff] hover:underline font-medium cursor-pointer disabled:opacity-50"
                >
                  Resend Code
                </button>
              </div>
            </>
          ) : (
            <>
              {mode === 'signup' && (
                <div>
                  <label className="block text-[11px] font-mono text-[#5b616e] dark:text-[#a8acb3] uppercase tracking-wider mb-1.5 font-semibold">
                    Full Name
                  </label>
                  <div className="relative">
                    <UserIcon className="absolute left-3.5 top-3 h-4 w-4 text-[#7c828a]" />
                    <input
                      type="text"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g. Piyush Sharma"
                      className="w-full rounded-xl border border-[#dee1e6] dark:border-white/10 bg-[#f7f7f7] dark:bg-[#0a0b0d] pl-10 pr-3.5 py-2.5 text-xs text-[#0a0b0d] dark:text-white placeholder-[#7c828a] focus:border-[#0052ff] focus:outline-none focus:ring-1 focus:ring-[#0052ff] transition-all font-sans"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-[11px] font-mono text-[#5b616e] dark:text-[#a8acb3] uppercase tracking-wider mb-1.5 font-semibold">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#7c828a]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="investor@domain.com"
                    className="w-full rounded-xl border border-[#dee1e6] dark:border-white/10 bg-[#f7f7f7] dark:bg-[#0a0b0d] pl-10 pr-3.5 py-2.5 text-xs text-[#0a0b0d] dark:text-white placeholder-[#7c828a] focus:border-[#0052ff] focus:outline-none focus:ring-1 focus:ring-[#0052ff] transition-all font-sans"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-[#5b616e] dark:text-[#a8acb3] uppercase tracking-wider mb-1.5 font-semibold">
                  Password
                </label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#7c828a]" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••••••"
                    className="w-full rounded-xl border border-[#dee1e6] dark:border-white/10 bg-[#f7f7f7] dark:bg-[#0a0b0d] pl-10 pr-10 py-2.5 text-xs text-[#0a0b0d] dark:text-white placeholder-[#7c828a] focus:border-[#0052ff] focus:outline-none focus:ring-1 focus:ring-[#0052ff] transition-all font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-3 text-[#7c828a] hover:text-[#0a0b0d] dark:hover:text-white transition-colors"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="cb-pill-btn-primary w-full mt-5 py-3 text-xs font-semibold shadow-sm cursor-pointer disabled:opacity-50"
              >
                {isLoading ? (
                  <span className="flex items-center justify-center gap-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Processing...</span>
                  </span>
                ) : (
                  <span>{mode === 'signin' ? 'Sign In to EquiAgentic' : 'Send Verification Code'}</span>
                )}
              </button>
            </>
          )}
        </form>
      </div>
    </div>
  );
};
