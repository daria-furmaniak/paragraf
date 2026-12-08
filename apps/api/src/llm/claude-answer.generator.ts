import Anthropic from '@anthropic-ai/sdk';
import { Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { answerToolInputSchema, modelAnswerSchema } from '../ask/answer.schema.js';
import type { AnswerGenerator, GeneratedAnswer } from './answer-generator.js';

const TOOL_NAME = 'submit_answer';

@Injectable()
export class ClaudeAnswerGenerator implements AnswerGenerator {
  private client?: Anthropic;
  private readonly model: string;
  private readonly maxTokens: number;

  constructor(private readonly config: ConfigService) {
    this.model = config.get<string>('ANTHROPIC_MODEL', 'claude-haiku-5-5');
    this.maxTokens = Number(config.get('ANTHROPIC_MAX_TOKENS', 2048));
  }

  async generate(system: string, userMessage: string): Promise<GeneratedAnswer> {
    const response = await this.getClient().messages.create({
      model: this.model,
      max_tokens: this.maxTokens,
      system,
      messages: [{ role: 'user', content: userMessage }],
      tools: [
        {
          name: TOOL_NAME,
          description: 'Submit the final answer with its status and citations.',
          input_schema: answerToolInputSchema,
        },
      ],
      tool_choice: { type: 'tool', name: TOOL_NAME },
    });

    // A cut-off tool call has missing fields, so report the real cause instead of a schema error.
    if (response.stop_reason === 'max_tokens') {
      throw new Error(
        `The answer was cut off at ${this.maxTokens} output tokens (ANTHROPIC_MAX_TOKENS)`,
      );
    }

    const toolUse = response.content.find((block) => block.type === 'tool_use');
    if (!toolUse || toolUse.type !== 'tool_use') {
      throw new Error('The model did not return a structured answer');
    }

    return {
      answer: modelAnswerSchema.parse(toolUse.input),
      model: response.model,
      usage: {
        inputTokens: response.usage.input_tokens,
        outputTokens: response.usage.output_tokens,
      },
    };
  }

  private getClient(): Anthropic {
    // Created lazily, so that the app (and its health check) starts without the key.
    this.client ??= new Anthropic({
      apiKey: this.config.getOrThrow<string>('ANTHROPIC_API_KEY'),
    });
    return this.client;
  }
}
