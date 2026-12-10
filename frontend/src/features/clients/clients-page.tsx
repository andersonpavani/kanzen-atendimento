/** Tela de Clientes: listagem com pesquisa, filtro, paginação e CRUD. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Building2, History, Pencil, Plus, Search, ToggleLeft, ToggleRight } from "lucide-react";

import { clientsService, type ClientListParams } from "@/services/clients.service";
import { ApiError } from "@/lib/api";
import { formatCnpj, formatDateTime, isValidCnpj } from "@/lib/utils";
import type { Client } from "@/types";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";

const clientSchema = z.object({
  legal_name: z.string().trim().min(3, "Informe a razão social (mínimo 3 caracteres)."),
  trade_name: z.string().trim().optional(),
  cnpj: z
    .string()
    .transform((value) => value.replace(/\D/g, ""))
    .pipe(
      z
        .string()
        .length(14, "O CNPJ deve conter 14 dígitos.")
        .regex(/^\d{14}$/, "Apenas dígitos são aceitos.")
        .refine(isValidCnpj, "CNPJ inválido (dígitos verificadores)."),
    ),
});

type ClientFormValues = z.infer<typeof clientSchema>;

interface ClientDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  client: Client | null; // null = criação
}

function ClientDialog({ open, onOpenChange, client }: ClientDialogProps) {
  const queryClient = useQueryClient();
  const isEdit = client !== null;

  const form = useForm<ClientFormValues>({
    resolver: zodResolver(clientSchema),
    defaultValues: {
      legal_name: client?.legal_name ?? "",
      trade_name: client?.trade_name ?? "",
      cnpj: client?.cnpj ?? "",
    },
    values: {
      legal_name: client?.legal_name ?? "",
      trade_name: client?.trade_name ?? "",
      cnpj: client?.cnpj ?? "",
    },
  });

  const mutation = useMutation({
    mutationFn: (values: ClientFormValues) => {
      const payload = {
        legal_name: values.legal_name,
        trade_name: values.trade_name?.trim() ? values.trade_name.trim() : null,
        cnpj: values.cnpj,
      };
      return isEdit ? clientsService.update(client.id, payload) : clientsService.create(payload);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["clients"] });
      onOpenChange(false);
      form.reset();
    },
    onError: (error) => {
      form.setError("root", {
        message: error instanceof ApiError ? error.message : "Erro inesperado.",
      });
    },
  });

  const rootError = form.formState.errors.root?.message;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{isEdit ? "Editar cliente" : "Novo cliente"}</DialogTitle>
          <DialogDescription>
            {isEdit
              ? "Atualize os dados cadastrais do cliente."
              : "Cadastre um novo cliente com razão social e CNPJ."}
          </DialogDescription>
        </DialogHeader>

        <Form {...form}>
          <form
            onSubmit={form.handleSubmit((values) => mutation.mutate(values))}
            className="space-y-4"
            noValidate
          >
            {rootError && <p className="text-sm text-destructive">{rootError}</p>}

            <FormField
              control={form.control}
              name="legal_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Razão social</FormLabel>
                  <FormControl>
                    <Input placeholder="Empresa Exemplo Ltda" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="trade_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Nome fantasia (opcional)</FormLabel>
                  <FormControl>
                    <Input placeholder="Empresa Exemplo" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="cnpj"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>CNPJ</FormLabel>
                  <FormControl>
                    <Input
                      placeholder="11.222.333/0001-81"
                      inputMode="numeric"
                      maxLength={18}
                      onChange={(event) => {
                        const digits = event.target.value.replace(/\D/g, "").slice(0, 14);
                        field.onChange(digits);
                        event.target.value = formatCnpj(digits);
                      }}
                      value={formatCnpj(field.value)}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
                Cancelar
              </Button>
              <Button type="submit" disabled={mutation.isPending}>
                {mutation.isPending ? "Salvando..." : "Salvar"}
              </Button>
            </div>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  );
}

export function ClientsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [page, setPage] = useState(1);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Client | null>(null);

  const params: ClientListParams = {
    page,
    limit: 10,
    search: search.trim() || undefined,
    is_active: statusFilter === "all" ? undefined : statusFilter === "active",
  };

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["clients", params],
    queryFn: () => clientsService.list(params),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      clientsService.setStatus(id, isActive),
    onSuccess: async (updated) => {
      await queryClient.invalidateQueries({ queryKey: ["clients"] });
      toast.success(updated.is_active ? "Cliente ativado." : "Cliente desativado.");
    },
    onError: (error) => {
      toast.error(
        error instanceof ApiError ? error.message : "Não foi possível alterar a situação.",
      );
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold">Clientes</h1>
          <p className="text-sm text-muted-foreground">
            Cadastro de clientes atendidos pela Kanzen.
          </p>
        </div>
        <Button
          onClick={() => {
            setEditing(null);
            setDialogOpen(true);
          }}
        >
          <Plus className="size-4" />
          Novo cliente
        </Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative w-full max-w-sm">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Pesquisar razão social, fantasia ou CNPJ"
            className="pl-9"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </div>
        <Select
          value={statusFilter}
          onValueChange={(value) => {
            setStatusFilter(value);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-full sm:w-44">
            <SelectValue placeholder="Situação" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas as situações</SelectItem>
            <SelectItem value="active">Ativos</SelectItem>
            <SelectItem value="inactive">Inativos</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="overflow-x-auto rounded-lg border bg-card">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Razão social</TableHead>
              <TableHead>Nome fantasia</TableHead>
              <TableHead>CNPJ</TableHead>
              <TableHead>Situação</TableHead>
              <TableHead>Criado em</TableHead>
              <TableHead className="text-right">Ações</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading &&
              Array.from({ length: 5 }).map((_, index) => (
                <TableRow key={index}>
                  <TableCell colSpan={6}>
                    <Skeleton className="h-5 w-full" />
                  </TableCell>
                </TableRow>
              ))}

            {isError && (
              <TableRow>
                <TableCell colSpan={6} className="py-8 text-center text-destructive">
                  {error instanceof ApiError ? error.message : "Erro ao carregar clientes."}
                </TableCell>
              </TableRow>
            )}

            {data?.items.map((client) => (
              <TableRow key={client.id}>
                <TableCell className="font-medium">
                  <Link
                    to={`/clients/${client.id}`}
                    className="flex items-center gap-2 hover:text-primary hover:underline"
                    title="Ver histórico de atendimentos"
                  >
                    <Building2 className="size-4 text-muted-foreground" />
                    {client.legal_name}
                  </Link>
                </TableCell>
                <TableCell className="text-muted-foreground">{client.trade_name ?? "—"}</TableCell>
                <TableCell className="font-mono text-sm">{formatCnpj(client.cnpj)}</TableCell>
                <TableCell>
                  <Badge variant={client.is_active ? "outline" : "destructive"}>
                    {client.is_active ? "Ativo" : "Inativo"}
                  </Badge>
                </TableCell>
                <TableCell className="text-muted-foreground">
                  {formatDateTime(client.created_at)}
                </TableCell>
                <TableCell className="text-right">
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" size="icon" title="Histórico" asChild>
                      <Link to={`/clients/${client.id}`} aria-label="Ver histórico">
                        <History className="size-4" />
                      </Link>
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      title="Editar"
                      onClick={() => {
                        setEditing(client);
                        setDialogOpen(true);
                      }}
                    >
                      <Pencil className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      title={client.is_active ? "Desativar" : "Ativar"}
                      disabled={statusMutation.isPending}
                      onClick={() =>
                        statusMutation.mutate({ id: client.id, isActive: !client.is_active })
                      }
                    >
                      {client.is_active ? (
                        <ToggleRight className="size-4" />
                      ) : (
                        <ToggleLeft className="size-4" />
                      )}
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}

            {data && data.items.length === 0 && !isLoading && (
              <TableRow>
                <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                  Nenhum cliente encontrado.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>

      {data && data.pages > 1 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>
            Página {data.page} de {data.pages} — {data.total} registro(s)
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Anterior
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= data.pages}
              onClick={() => setPage((current) => current + 1)}
            >
              Próxima
            </Button>
          </div>
        </div>
      )}

      <ClientDialog open={dialogOpen} onOpenChange={setDialogOpen} client={editing} />
    </div>
  );
}
