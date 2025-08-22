import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { useAuth } from "@/contexts/AuthContext";
import { 
  User, 
  Calendar, 
  MessageSquare, 
  Trophy, 
  Star,
  Clock,
  Zap,
  Target,
  Mail,
  Heart
} from "lucide-react";
import farmBackground from "@/assets/farm-background.jpg";

const Profile = () => {
  const { user } = useAuth();

  const mockStats = {
    conversas: 127,
    tempoTotal: "24h 35m",
    topicosDiscutidos: ["Cultivo", "Pesca", "Relacionamentos", "Mineração"],
    nivel: "Fazendeiro Experiente",
    conquistas: [
      { name: "Primeiro Chat", description: "Iniciou sua primeira conversa", unlocked: true },
      { name: "Perguntador", description: "Fez 50 perguntas", unlocked: true },
      { name: "Especialista em Cultivo", description: "Dominou dicas de agricultura", unlocked: true },
      { name: "Mestre da Pesca", description: "Aprendeu todos os segredos da pesca", unlocked: false },
    ]
  };

  return (
    <div className="min-h-screen bg-gradient-sky relative overflow-hidden">
      {/* Background Image */}
      <div 
        className="absolute inset-0 opacity-5 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      
      <div className="max-w-4xl mx-auto p-6 space-y-6 relative z-10">
        {/* Header do Perfil */}
        <Card className="bg-gradient-harvest border-accent/20">
          <CardHeader className="text-center">
            <div className="flex flex-col items-center space-y-4">
              <Avatar className="w-24 h-24 border-4 border-accent">
                <AvatarImage src={user?.avatar_url} alt="Avatar do usuário" />
                <AvatarFallback className="text-lg font-bold bg-primary text-primary-foreground">
                  {user?.username?.charAt(0).toUpperCase() || 'U'}
                </AvatarFallback>
              </Avatar>
              
              <div className="space-y-2">
                <CardTitle className="text-2xl text-foreground">{user?.username}</CardTitle>
                <div className="flex items-center justify-center gap-2 text-muted-foreground">
                  <Mail className="w-4 h-4" />
                  <span>{user?.email}</span>
                </div>
                <p className="text-muted-foreground">
                  Membro desde {user?.created_at ? new Date(user.created_at).toLocaleDateString() : 'N/A'}
                </p>
                <Badge variant="secondary" className="bg-accent text-accent-foreground">
                  <Star className="w-3 h-3 mr-1" />
                  {user?.is_admin ? 'Administrador' : 'Fazendeiro'}
                </Badge>
              </div>
            </div>
          </CardHeader>
        </Card>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card className="bg-card/90 backdrop-blur-sm border-border/50">
            <CardContent className="p-6 text-center">
              <MessageSquare className="h-8 w-8 mx-auto text-primary mb-2" />
              <div className="text-2xl font-bold text-foreground">{mockStats.conversas}</div>
              <div className="text-sm text-muted-foreground">Conversas</div>
            </CardContent>
          </Card>

          <Card className="bg-card/90 backdrop-blur-sm border-border/50">
            <CardContent className="p-6 text-center">
              <Clock className="h-8 w-8 mx-auto text-primary mb-2" />
              <div className="text-2xl font-bold text-foreground">{mockStats.tempoTotal}</div>
              <div className="text-sm text-muted-foreground">Tempo Total</div>
            </CardContent>
          </Card>

          <Card className="bg-card/90 backdrop-blur-sm border-border/50">
            <CardContent className="p-6 text-center">
              <Star className="h-8 w-8 mx-auto text-primary mb-2" />
              <div className="text-2xl font-bold text-foreground">{mockStats.topicosDiscutidos.length}</div>
              <div className="text-sm text-muted-foreground">Tópicos Dominados</div>
            </CardContent>
          </Card>
        </div>

        {/* Topics */}
        <Card className="bg-card/90 backdrop-blur-sm border-border/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Heart className="h-5 w-5 text-primary" />
              Tópicos Favoritos
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {mockStats.topicosDiscutidos.map((topico) => (
                <Badge 
                  key={topico} 
                  variant="outline" 
                  className="bg-gradient-harvest/10 border-primary/20"
                >
                  {topico}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Achievements */}
        <Card className="bg-card/90 backdrop-blur-sm border-border/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Trophy className="h-5 w-5 text-primary" />
              Conquistas
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4">
              {mockStats.conquistas.map((conquista, index) => (
                <div key={index} className="flex items-center gap-4 p-3 rounded-lg bg-muted/20">
                  <div className={`p-2 rounded-full ${conquista.unlocked ? 'bg-gradient-farm' : 'bg-muted'}`}>
                    <Trophy className={`h-4 w-4 ${conquista.unlocked ? 'text-white' : 'text-muted-foreground'}`} />
                  </div>
                  <div className="flex-1">
                    <div className={`font-medium ${conquista.unlocked ? 'text-foreground' : 'text-muted-foreground'}`}>
                      {conquista.name}
                    </div>
                    <div className="text-sm text-muted-foreground">
                      {conquista.description}
                    </div>
                  </div>
                  {conquista.unlocked && (
                    <Badge className="bg-gradient-farm text-white">
                      Desbloqueada
                    </Badge>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Profile;