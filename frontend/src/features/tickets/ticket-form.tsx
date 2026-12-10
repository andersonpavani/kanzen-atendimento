/** Formulário de criação e edição de atendimentos (compartilhado). */
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { ArrowLeft } from "lucide-react";

import { clientsService } from "@/services/clients.service";
import { ticketsService } from "@/services/tickets.service";
import { usersService } from "@/services/users.service";
import { ApiError } from "@/lib/api";
import { LABEL_ORDER } from "@/lib/labels";
import { richTextToPlainText } from "@/lib/richtext";
import { useDebounced } from "@/lib/use-debounced";
import type { RichTextDoc, Ticket, TicketLabel } from "@/types";
import { LabelChip } from "@/components/chips";
import { Combobox, type ComboboxOption } from "@/components/combobox";
import { RequesterInput } from "@/components/requester-input";
import { RichTextEditor } from "@/components/rich-text-editor";
import { Button } from "@/components/ui/button";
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

const ticketSchema = z.object({
  client_id: z.string().min(1, "Selecione o cliente."),
  requester: z
    .string()
    .trim()
    .min(1, "Informe o nome do solicitante.")
    .max(200, "Máximo de 200 caracteres."),
  description: z.custom<RichTextDoc>(
    (value) => Boolean(value) && richTextToPlainText(value as RichTextDoc).length > 0,
    { message: "A descrição é obrigatória." },
  ),
  label: z.enum(LABEL_ORDER as [TicketLabel, ...TicketLabel[]], {
    message: "Selecione exatamente uma etiqueta.",
  }),
  assignee_id: z.string().nullable(),
});

type TicketFormValues = z.infer<typeof ticketSchema>;

interface TicketFormProps {
  /** `null` em criação; preenchido na edição. */
  ticket?: Ticket | null;
}

export function TicketForm({ ticket = null }: TicketFormProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isEdit = ticket !== null;

  const [clientQuery, setClientQuery] = useState("");
  const debouncedClientQuery = useDebounced(clientQuery);

  const form = useForm<TicketFormValues>({
    resolver: zodResolver(ticketSchema),
    defaultValues: {
      client_id: ticket?.client.id ?? "",
      requester: ticket?.requester ?? "",
      description: ticket?.description ?? { type: "doc", content: [{ type: "paragraph" }] },
      label: ticket?.label ?? ("DUVIDA" as TicketLabel),
      assignee_id: ticket?.assignee?.id ?? null,
    },
  });

  const { data: clients, isLoading: clientsLoading } = useQuery({
    queryKey: ["clients", "combo", { search: debouncedClientQuery, limit: 10 }],
    queryFn: () =>
      clientsService.list({
        search: debouncedClientQuery || undefined,
        limit: 10,
        sort: "legal_name",
      }),
  });

  const { data: users } = useQuery({
    queryKey: ["users", "active", { limit: 100 }],
    queryFn: () => usersService.list({ limit: 100, is_active: true, sort: "name" }),
  });

  const clientOptions: ComboboxOption[] = useMemo(
    () =>
      (clients?.items ?? []).map((client) => ({
        value: client.id,
        label: client.legal_name,
        description: client.trade_name ? `${client.trade_name} · ${client.cnpj}` : client.cnpj,
      })),
    [clients],
  );

  const activeUsers = users?.items ?? [];
  const currentAssignee = ticket?.assignee ?? null;
  const missingCurrentAssignee =
    currentAssignee && !activeUsers.some((user) => user.id === currentAssignee.id)
      ? currentAssignee
      : null;

  const clientId = useWatch({ control: form.control, name: "client_id" });
  const selectedClient = useMemo(
    () => (clients?.items ?? []).find((client) => client.id === clientId) ?? null,
    [clients, clientId],
  );

  const mutation = useMutation({
    mutationFn: (values: TicketFormValues) => {
      const payload = {
        client_id: values.client_id,
        requester: values.requester.trim(),
        description: values.description,
        label: values.label,
        assignee_id: values.assignee_id || null,
      };
      return isEdit ? ticketsService.update(ticket.id, payload) : ticketsService.create(payload);
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ["backlog"] });
      await queryClient.invalidateQueries({ queryKey: ["tickets"] });
      await queryClient.invalidateQueries({ queryKey: ["ticket", saved.id] });
      await queryClient.invalidateQueries({ queryKey: ["client-tickets"] });
      await queryClient.invalidateQueries({ queryKey: ["sprint-board"] });
      await queryClient.invalidateQueries({ queryKey: ["sprints"] });
      toast.success(isEdit ? "Atendimento atualizado." : "Atendimento criado.");
      navigate(`/tickets/${saved.id}`);
    },
    onError: (error) => {
      form.setError("root", {
        message: error instanceof ApiError ? error.message : "Erro inesperado.",
      });
      toast.error(error instanceof ApiError ? error.message : "Erro inesperado.");
    },
  });

  const rootError = form.formState.errors.root?.message;

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" onClick={() => navigate(-1)} title="Voltar">
          <ArrowLeft className="size-4" />
        </Button>
        <div>
          <h1 className="text-xl font-semibold">
            {isEdit ? `Editar ${ticket.number}` : "Novo atendimento"}
          </h1>
          <p className="text-sm text-muted-foreground">
            {isEdit
              ? "Número, localização e situação não são alteráveis nesta edição."
              : "O número é gerado automaticamente e o atendimento nasce no backlog."}
          </p>
        </div>
      </div>

      <Form {...form}>
        <form
          onSubmit={form.handleSubmit((values) => mutation.mutate(values))}
          className="space-y-5 rounded-lg border bg-card p-4 sm:p-6"
          noValidate
        >
          {rootError && (
            <p className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {rootError}
            </p>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              control={form.control}
              name="client_id"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Cliente *</FormLabel>
                  <FormControl>
                    <Combobox
                      options={clientOptions}
                      value={field.value || null}
                      selectedLabel={
                        selectedClient?.legal_name ?? ticket?.client.legal_name ?? null
                      }
                      loading={clientsLoading}
                      placeholder="Pesquisar cliente..."
                      searchPlaceholder="Razão social, fantasia ou CNPJ"
                      emptyText="Nenhum cliente encontrado."
                      onChange={field.onChange}
                      onSearchChange={setClientQuery}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="requester"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Solicitante *</FormLabel>
                  <FormControl>
                    <RequesterInput
                      id={field.name}
                      clientId={clientId || null}
                      value={field.value}
                      onChange={field.onChange}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>

          <FormField
            control={form.control}
            name="label"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Etiqueta *</FormLabel>
                <FormControl>
                  <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Etiqueta">
                    {LABEL_ORDER.map((code) => (
                      <button
                        key={code}
                        type="button"
                        role="radio"
                        aria-checked={field.value === code}
                        onClick={() => field.onChange(code)}
                        className="rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
                      >
                        <LabelChip
                          label={code}
                          className={
                            field.value === code
                              ? "ring-2 ring-primary ring-offset-2 ring-offset-background"
                              : "opacity-70 transition-opacity hover:opacity-100"
                          }
                        />
                      </button>
                    ))}
                  </div>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="description"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Descrição *</FormLabel>
                <FormControl>
                  <RichTextEditor value={field.value} onChange={field.onChange} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="assignee_id"
            render={({ field }) => (
              <FormItem className="sm:max-w-sm">
                <FormLabel>Responsável (opcional)</FormLabel>
                <FormControl>
                  <Select
                    value={field.value ?? "none"}
                    onValueChange={(value) => field.onChange(value === "none" ? null : value)}
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue placeholder="Sem responsável" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="none">Sem responsável</SelectItem>
                      {missingCurrentAssignee && (
                        <SelectItem value={missingCurrentAssignee.id}>
                          {missingCurrentAssignee.name} (inativo)
                        </SelectItem>
                      )}
                      {activeUsers.map((user) => (
                        <SelectItem key={user.id} value={user.id}>
                          {user.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <div className="flex justify-end gap-2 border-t pt-4">
            <Button type="button" variant="outline" onClick={() => navigate(-1)}>
              Cancelar
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending
                ? "Salvando..."
                : isEdit
                  ? "Salvar alterações"
                  : "Criar atendimento"}
            </Button>
          </div>
        </form>
      </Form>
    </div>
  );
}
