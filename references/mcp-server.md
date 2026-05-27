# Working TypeScript MCP Server for Listonic (from WavyWare/listonic-mcp)

This is a complete, working implementation of a Listonic client as an MCP server.
Use it as reference for the API flow, auth, headers, and endpoint behavior.

Source: https://github.com/WavyWare/listonic-mcp

```typescript
import axios, { type AxiosInstance } from 'axios';

export interface ListonicToken {
    access_token: string;
    refresh_token: string;
    token_type?: string;
    expires_in?: number;
}

export interface ShoppingList {
    Id: string;
    Name: string;
    Active: number;
    ItemsCount: number;
    [key: string]: any;
}

export interface ListItem {
    Id: number;
    Name: string;
    Checked: number;
    [key: string]: any;
}

export class ListonicClient {
    private axiosInstance: AxiosInstance;
    private accessToken: string | null = null;
    private refreshToken: string | null = null;
    private culture: string = 'pl-PL';
    private regionCode: string = 'PL';
    private deviceId: string = 'mcp-server-node';
    private clientAuth: string = 'Basic bGlzdG9uaWNhbmRyb2lkOmkxZldYd3dYTzZVSVdlemNaeWt4';

    constructor() {
        this.axiosInstance = axios.create({
            baseURL: 'https://api.listonic.com/api',
            timeout: 30000,
        });
    }

    setAuth(accessToken: string, refreshToken: string) {
        this.accessToken = accessToken;
        this.refreshToken = refreshToken;
    }

    getRefreshToken(): string | null {
        return this.refreshToken;
    }

    private async ensureToken(): Promise<string> {
        if (!this.accessToken) {
            if (this.refreshToken) {
                await this.refreshTokens();
            } else {
                throw new Error('No authentication tokens provided. Please login first.');
            }
        }
        return this.accessToken!;
    }

    private getHeaders() {
        return {
            'Authorization': `Bearer ${this.accessToken}`,
            'Culture': this.culture,
            'RegionCode': this.regionCode,
            'ClientAuthorization': this.clientAuth,
            'Content-Type': 'application/json',
            'DeviceId': this.deviceId,
            'Version': 'a:8.34.1',
        };
    }

    async login(email?: string, password?: string, refreshToken?: string): Promise<ListonicToken> {
        const headers = {
            'Content-Type': 'text/plain',
            'Culture': this.culture,
            'RegionCode': this.regionCode,
            'ClientAuthorization': this.clientAuth,
        };

        let url = '';
        let payload = '';

        if (refreshToken) {
            url = '/loginextended?provider=refresh_token';
            payload = `refresh_token=${refreshToken}`;
        } else if (email && password) {
            url = '/loginextended?provider=password';
            payload = `email=${encodeURIComponent(email)}&password=${encodeURIComponent(password)}`;
        } else {
            throw new Error('Email/password or refresh token required for login');
        }

        try {
            const response = await this.axiosInstance.post<ListonicToken>(url, payload, { headers });
            this.accessToken = response.data.access_token;
            this.refreshToken = response.data.refresh_token;
            return response.data;
        } catch (error: any) {
            console.error('Login failed:', error.response?.data || error.message);
            throw new Error(`Login failed: ${error.response?.statusText || error.message}`);
        }
    }

    async refreshTokens(): Promise<ListonicToken> {
        if (!this.refreshToken) {
            throw new Error('No refresh token available');
        }
        return this.login(undefined, undefined, this.refreshToken);
    }

    async getLists(): Promise<ShoppingList[]> {
        await this.ensureToken();
        try {
            const response = await this.axiosInstance.get<ShoppingList[]>('/lists', {
                headers: this.getHeaders(),
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.getLists();
            }
            throw error;
        }
    }

    async getListItems(listId: string): Promise<ListItem[]> {
        await this.ensureToken();
        try {
            const response = await this.axiosInstance.get<ListItem[]>(`/lists/${listId}/items`, {
                headers: this.getHeaders(),
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.getListItems(listId);
            }
            throw error;
        }
    }

    async addItem(listId: string, name: string): Promise<any> {
        await this.ensureToken();
        const payload = { Name: name };
        try {
            const response = await this.axiosInstance.post(`/lists/${listId}/items`, payload, {
                headers: this.getHeaders(),
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.addItem(listId, name);
            }
            throw error;
        }
    }

    async removeItem(listId: string, itemIds: number[]): Promise<any> {
        await this.ensureToken();
        try {
            const response = await this.axiosInstance.delete(`/lists/${listId}/multipleitems`, {
                headers: this.getHeaders(),
                data: itemIds,
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.removeItem(listId, itemIds);
            }
            throw error;
        }
    }

    async createList(name: string): Promise<ShoppingList> {
        await this.ensureToken();
        const payload = {
            Name: name,
            Active: 1,
            SortMode: 0,
            SortOrder: 4,
            Shares: [],
            Items: []
        };
        try {
            const response = await this.axiosInstance.post<ShoppingList>('/lists', payload, {
                headers: this.getHeaders(),
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.createList(name);
            }
            throw error;
        }
    }

    async updateItem(listId: string, itemId: number, updates: { Checked?: boolean; Name?: string }): Promise<any> {
        await this.ensureToken();
        const payload: any = {};
        if (updates.Checked !== undefined) payload.Checked = updates.Checked ? 1 : 0;
        if (updates.Name !== undefined) payload.Name = updates.Name;

        try {
            const response = await this.axiosInstance.patch(`/lists/${listId}/items/${itemId}`, payload, {
                headers: this.getHeaders(),
            });
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 401) {
                await this.refreshTokens();
                return this.updateItem(listId, itemId, updates);
            }
            throw error;
        }
    }
}
```

## Key differences from Python HA implementation

1. Uses `ClientAuthorization: Basic bGlzdG9uaWNhbmRyb2lkOmkxZldYd3dYTzZVSVdlemNaeWt4` (Android client)
2. Login payload is `text/plain`, not form-urlencoded
3. Refresh token login uses `provider=refresh_token` with plain text body
4. Additional headers: `Culture`, `RegionCode`, `DeviceId`, `Version`
