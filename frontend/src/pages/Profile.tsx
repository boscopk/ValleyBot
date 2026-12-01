import { useRef } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Mail, Calendar, Star, Camera, Loader2 } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/contexts/AuthContext";
import { useUpdateProfile, useUploadAvatar } from "@/hooks/useProfile";
import { FeedbackDialog } from "@/components/FeedbackDialog";
import { DonationDialog } from "@/components/DonationDialog";
import farmBackground from "@/assets/farm-background.jpg";

const MAX_AVATAR_SIZE = 5 * 1024 * 1024; // 5MB

const schema = z.object({
  username: z
    .string()
    .min(3, "Mínimo de 3 caracteres")
    .max(20, "Máximo de 20 caracteres"),
  bio: z.string().max(280, "Máximo de 280 caracteres"),
});

type Values = z.infer<typeof schema>;

const Profile = () => {
  const { user } = useAuth();
  const updateProfile = useUpdateProfile();
  const uploadAvatar = useUploadAvatar();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    // `values` (em vez de `defaultValues`) resincroniza o form sempre que o
    // perfil do contexto muda — inclusive depois de salvar.
    values: {
      username: user?.username ?? "",
      bio: user?.bio ?? "",
    },
  });

  const onSubmit = handleSubmit((data) => {
    updateProfile.mutate({ username: data.username, bio: data.bio || null });
  });

  const handleAvatarClick = () => fileInputRef.current?.click();

  const handleAvatarChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    if (!file.type.startsWith("image/")) {
      toast.error("Selecione um arquivo de imagem.");
      return;
    }
    if (file.size > MAX_AVATAR_SIZE) {
      toast.error("Imagem muito grande (máximo de 5MB).");
      return;
    }
    uploadAvatar.mutate(file);
  };

  return (
    <div className="min-h-screen bg-gradient-sky relative overflow-hidden">
      {/* Background Image */}
      <div
        className="absolute inset-0 opacity-5 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />

      <div className="max-w-2xl mx-auto p-6 space-y-6 relative z-10">
        {/* Header do Perfil */}
        <Card className="panel-wood border-0">
          <CardHeader className="text-center">
            <div className="flex flex-col items-center space-y-4">
              <div className="relative">
                <Avatar className="w-24 h-24 border-4 border-wood-dark shadow-soft">
                  <AvatarImage src={user?.avatar_url ?? undefined} alt="Avatar do usuário" />
                  <AvatarFallback className="text-lg font-bold bg-primary text-primary-foreground">
                    {user?.username?.charAt(0).toUpperCase() ?? "U"}
                  </AvatarFallback>
                </Avatar>
                <button
                  type="button"
                  onClick={handleAvatarClick}
                  disabled={uploadAvatar.isPending}
                  className="absolute -bottom-1 -right-1 flex h-8 w-8 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-soft hover:opacity-90 disabled:opacity-50 transition-smooth"
                  aria-label="Trocar foto de perfil"
                >
                  {uploadAvatar.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Camera className="h-4 w-4" />
                  )}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={handleAvatarChange}
                />
              </div>

              <div className="space-y-2">
                <CardTitle className="text-2xl text-wood-ink">
                  {user?.username || "Fazendeiro"}
                </CardTitle>
                <div className="flex items-center justify-center gap-2 text-wood-ink/70">
                  <Mail className="w-4 h-4" />
                  <span>{user?.email}</span>
                </div>
                <p className="flex items-center justify-center gap-2 text-sm text-wood-ink/70">
                  <Calendar className="w-4 h-4" />
                  Membro desde{" "}
                  {user?.created_at
                    ? new Date(user.created_at).toLocaleDateString("pt-BR")
                    : "—"}
                </p>
                <Badge
                  variant="secondary"
                  className="border border-wood-dark/40 bg-card/90 text-wood-ink"
                >
                  <Star className="w-3 h-3 mr-1" />
                  {user?.is_admin ? "Administrador" : "Fazendeiro"}
                </Badge>
              </div>
            </div>
          </CardHeader>
        </Card>

        {/* Editar perfil */}
        <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
          <CardHeader>
            <CardTitle>Editar perfil</CardTitle>
            <CardDescription>Atualize seu nome de usuário e uma breve bio.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={onSubmit} className="space-y-4" noValidate>
              <div className="space-y-2">
                <Label htmlFor="username">Nome de usuário</Label>
                <Input id="username" autoComplete="username" {...register("username")} />
                {formState.errors.username && (
                  <p className="text-sm text-destructive">
                    {formState.errors.username.message}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="bio">Bio</Label>
                <Textarea
                  id="bio"
                  rows={3}
                  placeholder="Conte um pouco sobre sua fazenda..."
                  {...register("bio")}
                />
                {formState.errors.bio && (
                  <p className="text-sm text-destructive">{formState.errors.bio.message}</p>
                )}
              </div>
              <Button
                type="submit"
                className="rounded-xl bg-gradient-farm"
                disabled={updateProfile.isPending || !formState.isDirty}
              >
                {updateProfile.isPending ? "Salvando..." : "Salvar alterações"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Feedback e doação */}
        <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
          <CardHeader>
            <CardTitle>Comunidade</CardTitle>
            <CardDescription>
              Manda um feedback ou ajuda a manter o ValleyBot no ar.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <FeedbackDialog />
            <DonationDialog />
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Profile;
