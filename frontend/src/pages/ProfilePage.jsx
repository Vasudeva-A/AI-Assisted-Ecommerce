import { Mail, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { accountApi } from "../api/accountApi";
import { authApi } from "../api/authApi";
import { Alert } from "../components/Alert";
import { Avatar } from "../components/Avatar";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { ChangePasswordCard } from "../features/account/ChangePasswordCard";
import { DeactivateCard } from "../features/account/DeactivateCard";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const { showToast } = useToast();
  const fileInputRef = useRef(null);

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [errors, setErrors] = useState({});
  const [errorMessage, setErrorMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);
  const [resending, setResending] = useState(false);

  const handleSaveProfile = async (event) => {
    event.preventDefault();
    setSaving(true);
    setErrorMessage("");
    setErrors({});
    try {
      const res = await accountApi.updateProfile({ full_name: fullName, phone });
      setUser(res.user);
      showToast("Profile updated.", "success");
    } catch (err) {
      setErrorMessage(err.message);
      setErrors(err.fields || {});
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarSelected = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploadingAvatar(true);
    setErrorMessage("");
    try {
      const formData = new FormData();
      formData.append("avatar", file);
      const res = await accountApi.updateProfile(formData);
      setUser(res.user);
      showToast("Avatar updated.", "success");
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setUploadingAvatar(false);
      event.target.value = "";
    }
  };

  const handleRemoveAvatar = async () => {
    setUploadingAvatar(true);
    setErrorMessage("");
    try {
      const res = await accountApi.updateProfile({ remove_avatar: true });
      setUser(res.user);
      showToast("Avatar removed.", "info");
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setUploadingAvatar(false);
    }
  };

  const handleResendVerification = async () => {
    setResending(true);
    try {
      const res = await authApi.resendVerification(user.email);
      showToast(res.message, "info");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-4">
            <Avatar src={user?.avatar_url} name={user?.full_name} size="lg" />
            <div>
              <h2 className="text-xl font-semibold text-ink">{user?.full_name}</h2>
              <p className="text-sm text-ink-muted">{user?.email}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge tone="accent">{user?.role}</Badge>
                {user?.is_email_verified ? (
                  <Badge tone="success">Email verified</Badge>
                ) : (
                  <Badge tone="warning">Email not verified</Badge>
                )}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleAvatarSelected}
              className="hidden"
            />
            <Button
              variant="secondary"
              size="sm"
              loading={uploadingAvatar}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload className="h-4 w-4" />
              <span>Upload avatar</span>
            </Button>
            {user?.avatar_url && (
              <Button
                variant="ghost"
                size="sm"
                loading={uploadingAvatar}
                onClick={handleRemoveAvatar}
              >
                <Trash2 className="h-4 w-4" />
                <span>Remove</span>
              </Button>
            )}
          </div>
        </div>

        {!user?.is_email_verified && (
          <Alert variant="warning">
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <span>Please verify your email using the link printed in the server console.</span>
              <Button
                variant="secondary"
                size="sm"
                loading={resending}
                onClick={handleResendVerification}
              >
                <Mail className="h-4 w-4" />
                <span>Resend link</span>
              </Button>
            </div>
          </Alert>
        )}

        {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}

        <form onSubmit={handleSaveProfile} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Full name"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              error={errors.full_name}
              required
            />
            <Input
              label="Phone"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              error={errors.phone}
              placeholder="Optional"
            />
          </div>
          <Button type="submit" loading={saving}>
            Save changes
          </Button>
        </form>
      </Card>

      <ChangePasswordCard />
      <DeactivateCard />
    </div>
  );
}
