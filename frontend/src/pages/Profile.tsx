import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { User, MessageSquare, Trophy, Clock, Star, Heart } from "lucide-react";
import farmBackground from "@/assets/farm-background.jpg";

export default function Profile() {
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
      
      <div className="relative z-10 container mx-auto px-4 py-8 max-w-4xl">
        {/* Profile Header */}
        <Card className="mb-8 bg-card/90 backdrop-blur-sm border-border/50">
          <CardHeader className="pb-4">
            <div className="flex items-center gap-6">
              <Avatar className="h-20 w-20">
                <AvatarImage src="" alt="Fazendeiro" />
                <AvatarFallback className="bg-gradient-farm text-white text-2xl">F</AvatarFallback>
              </Avatar>
              <div className="flex-1">
                <CardTitle className="text-2xl">Fazendeiro</CardTitle>
                <CardDescription className="text-base mt-1">
                  Especialista em Stardew Valley
                </CardDescription>
                <Badge variant="secondary" className="mt-2 bg-gradient-farm text-white">
                  {mockStats.nivel}
                </Badge>
              </div>
            </div>
          </CardHeader>
        </Card>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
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
        <Card className="mb-8 bg-card/90 backdrop-blur-sm border-border/50">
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
            <CardDescription>
              Seu progresso como fazendeiro digital
            </CardDescription>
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
}